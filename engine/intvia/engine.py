"""InterviewEngine: the one public API for CLI, simulator and FastAPI (TDD §3.1)."""

import logging
from collections.abc import Callable
from concurrent.futures import Executor, ThreadPoolExecutor
from typing import Any, Literal, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command
from pydantic import BaseModel, TypeAdapter

from intvia.audio_store import AudioStore, InMemoryAudioStore
from intvia.clips import clip_path
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.documents import UnreadableDocument, extract_text
from intvia.events import AnswerEvent, ControlEvent, Event, Level, SilenceEvent, SttMeta, Turn
from intvia.graph.build import build_graph, memory_saver
from intvia.graph.deps import Clock, Deps, utc_now
from intvia.graph.state import InterviewState
from intvia.logic import timing
from intvia.logic.validate import check_setup
from intvia.providers import Providers
from intvia.providers.base import ProviderError
from intvia.records import Report

log = logging.getLogger("intvia.engine")
EVENT: TypeAdapter[AnswerEvent | SilenceEvent | ControlEvent] = TypeAdapter(Event)
Status = Literal["ready", "in_progress", "reporting", "done"]


class SetupError(ValueError):
    """Setup failed; `code` is a TDD §5 error code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SessionNotFound(KeyError):
    pass


class ReportNotReady(RuntimeError):
    pass


class InvalidState(RuntimeError):
    """Call not valid now (e.g. an event after the closing turn) -> 409 invalid_state."""


class SessionInfo(BaseModel):
    status: Status
    remaining_s: int
    last_transcript: str | None
    stt_fallback: bool
    scored_answers: int
    warning: str | None = None


OnReport = Callable[[str, Report], None]


class _Inline(Executor):
    """Runs report generation synchronously (tests, CLI)."""

    def submit(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Any:
        fn(*args, **kwargs)


class InterviewEngine:
    def __init__(
        self,
        policy: PolicyConfig,
        levels: LevelsConfig,
        providers: Providers,
        *,
        audio_store: AudioStore | None = None,
        checkpointer: BaseCheckpointSaver[Any] | None = None,
        clock: Clock = utc_now,
        on_report: OnReport | None = None,
        background: bool = True,
    ) -> None:
        self.cfg = policy
        self.providers = providers
        self.audio = audio_store or InMemoryAudioStore()
        self.saver = checkpointer or memory_saver()
        self.clock = clock
        self.on_report = on_report
        self.executor: Executor = ThreadPoolExecutor(max_workers=2) if background else _Inline()
        deps = Deps(policy, levels, providers.llm, providers.tts, self.audio, clock)
        self.deps = deps  # shared by every node
        self.graph = build_graph(deps, self.saver)

    # --- helpers ------------------------------------------------------------------------
    @staticmethod
    def _cfg(session_id: str) -> Any:
        return {"configurable": {"thread_id": session_id}}

    def _state(self, session_id: str) -> tuple[InterviewState, tuple[str, ...]]:
        snap = self.graph.get_state(self._cfg(session_id))
        if not snap.values:
            raise SessionNotFound(session_id)
        return snap.values, tuple(snap.next)  # type: ignore[return-value]

    def _turn(self, state: InterviewState) -> Turn:
        turn = state["last_turn"]
        audio = None
        if turn.audio_ref:
            path = clip_path(turn.audio_ref)
            if path is not None:
                audio = path.read_bytes() if path.exists() else None
            else:
                audio = self.audio.get(state["session_id"], turn.audio_ref)
        return turn.public(audio)

    # --- public API (TDD §3.1) -----------------------------------------------------------
    def start(
        self,
        resume_bytes: bytes,
        filename: str,
        jd_text: str,
        level: str,
        *,
        session_id: str,
    ) -> Turn:
        """Parse, plan and greet. The clock does not start until begin() (C11).
        `session_id` is a caller-made UUID4 (the API needs it before setup finishes)."""
        errors = check_setup(jd_text, level, self.cfg)
        if errors:
            raise SetupError(errors[0])
        try:
            resume_text = extract_text(resume_bytes)
        except UnreadableDocument:
            raise SetupError("resume_unreadable") from None
        sid = session_id
        lvl: Level = level  # type: ignore[assignment]  # checked by check_setup
        init: InterviewState = {
            "session_id": sid,
            "level": lvl,
            "resume_text": resume_text,
            "jd_text": jd_text,
        }
        state = cast(InterviewState, self.graph.invoke(init, self._cfg(sid)))
        code = state.get("error_code")
        if code:
            self.delete(sid)
            raise SetupError(code)
        return self._turn(state)

    def begin(self, session_id: str) -> None:
        """Start the 30-minute clock (POST /start)."""
        self._state(session_id)
        self.graph.update_state(self._cfg(session_id), {"started_at": self.clock()})

    def send(
        self, session_id: str, event: AnswerEvent | SilenceEvent | ControlEvent | dict[str, Any]
    ) -> Turn:
        """Resume the graph with one event; STT runs here, before the graph (C5)."""
        ev = EVENT.validate_python(event) if isinstance(event, dict) else event
        state, nxt = self._state(session_id)
        if nxt != ("listen",):
            raise InvalidState(f"session is not waiting for an event (next: {nxt})")
        if isinstance(ev, AnswerEvent):
            ev = self._transcribe(state, ev)
        payload = (
            ev.model_dump(mode="json", exclude={"audio"})
            if isinstance(ev, AnswerEvent)
            else ev.model_dump(mode="json")
        )
        result = self.graph.invoke(Command(resume=payload), self._cfg(session_id))
        turn = self._turn(cast(InterviewState, result))
        if turn.kind == "closing":
            self.executor.submit(self._finish, session_id)
        return turn

    def _transcribe(self, state: InterviewState, ev: AnswerEvent) -> AnswerEvent:
        if ev.audio is None:
            return ev.model_copy(update={"stt_meta": SttMeta(source="text")})
        skills = state["job"].required_skills[:30] if "job" in state else []
        prompt = ", ".join([*skills, state.get("current_topic") or ""]).strip(", ")
        try:
            tr = self.providers.stt.transcribe(ev.audio, initial_prompt=prompt, node="send")
            meta = SttMeta(source="whisper", audio_s=tr.audio_s)
            text = tr.text
        except ProviderError:
            log.warning("stt_fallback", extra={"session_id": state["session_id"]})
            meta = SttMeta(source="browser", stt_fallback=True)
            text = ev.fallback_text or ""
        return ev.model_copy(update={"audio": None, "text": text, "stt_meta": meta})

    def _finish(self, session_id: str) -> None:
        try:
            state = self.graph.invoke(Command(resume="report"), self._cfg(session_id))
        except Exception:  # background thread: log, never crash the API
            log.exception("report_failed", extra={"session_id": session_id})
            return
        report = state.get("report")
        if report is not None and self.on_report is not None:
            self.on_report(session_id, report)
            self.delete(session_id)  # FR-42: resume text, audio and checkpoints purged

    def end_early(self, session_id: str) -> Turn:
        """C9 partial report: mark ended_early, then send End (cleanup job)."""
        self.graph.update_state(self._cfg(session_id), {"ended_early": True})
        return self.send(session_id, ControlEvent(action="end"))

    def current_turn(self, session_id: str) -> Turn:
        """The last emitted turn, read only (POST /start returns the greeting this way)."""
        state, _ = self._state(session_id)
        turn = self._turn(state)
        remaining = timing.remaining_s(state.get("started_at"), self.clock(), self.cfg.interview)
        return turn.model_copy(update={"remaining_s": remaining})

    def report(self, session_id: str) -> Report:
        state, _ = self._state(session_id)
        report = state.get("report")
        if report is None:
            raise ReportNotReady(session_id)
        return report

    def status(self, session_id: str) -> SessionInfo:
        state, nxt = self._state(session_id)
        started = state.get("started_at")
        if state.get("report") is not None:
            status: Status = "done"
        elif nxt != ("listen",):
            status = "reporting"
        else:
            status = "in_progress" if started else "ready"
        last = next((e.transcript for e in reversed(state["history"]) if e.transcript), None)
        return SessionInfo(
            status=status,
            remaining_s=timing.remaining_s(started, self.clock(), self.cfg.interview),
            last_transcript=last,
            stt_fallback=state.get("stt_fallback", False),
            scored_answers=sum(1 for e in state["history"] if e.scored or e.no_answer),
            warning=state.get("warning"),
        )

    def delete(self, session_id: str) -> None:
        self.saver.delete_thread(session_id)
        self.audio.delete_session(session_id)
