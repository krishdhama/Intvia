"""Node failure paths (TDD §10 "Unit: nodes") and the C1 extension -> revisit -> WRAP path."""

import time
from typing import Any

import pytest
from engine_helpers import ANSWER, rig

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.events import AnswerEvent, ControlEvent, SilenceEvent
from intvia.graph.nodes.listen import route_event
from intvia.providers.fakes import FakeSTT, FakeTTS
from intvia.records import AgendaDraft, WrittenTurn
from intvia.schemas import AnswerAnalysis


@pytest.mark.parametrize(
    ("event", "route"),
    [
        ({"type": "answer", "text": "x"}, "transcribe"),
        ({"type": "silence", "phase": "pre_answer", "seconds": 8, "rung": 1}, "choose_move"),
        ({"type": "control", "action": "repeat"}, "choose_move"),
    ],
)
def test_route_event(event: dict[str, Any], route: str) -> None:
    assert route_event({"pending_event": event}) == route


def test_route_event_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="InvalidEvent"):
        route_event({"pending_event": {"type": "video"}})


def test_graph_pauses_at_listen_and_resumes(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    snap = r.engine.graph.get_state(r.engine._cfg(r.sid))
    assert snap.next == ("listen",) and snap.values["started_at"] == r.clock.now  # C11
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    assert r.engine.graph.get_state(r.engine._cfg(r.sid)).next == ("listen",)


def _all_values(obj: Any) -> list[Any]:
    if isinstance(obj, dict):
        return [v for x in obj.values() for v in _all_values(x)]
    if isinstance(obj, list | tuple):
        return [v for x in obj for v in _all_values(x)]
    if hasattr(obj, "model_dump"):
        return _all_values(obj.model_dump())
    return [obj]


def test_no_audio_bytes_in_any_checkpoint(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels, stt=FakeSTT("transcribed answer about caching with redis"))
    r.start()
    r.engine.send(r.sid, AnswerEvent(audio=b"\x1a\x45\xdf\xa3" * 1000))
    r.engine.send(r.sid, AnswerEvent(audio=b"\x1a\x45\xdf\xa3" * 1000))
    checkpoints = list(r.engine.saver.list(r.engine._cfg(r.sid)))
    assert len(checkpoints) > 5
    for cp in checkpoints:
        assert not any(isinstance(v, bytes) for v in _all_values(cp.checkpoint["channel_values"]))
    assert r.state()["history"][1].transcript == "transcribed answer about caching with redis"


def test_stt_failure_uses_fallback_text(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels, stt=FakeSTT(fail=True))
    r.start()
    r.engine.send(r.sid, AnswerEvent(audio=b"x", fallback_text="on-device transcript"))
    assert r.state()["history"][0].transcript == "on-device transcript"  # the warm-up answer
    assert r.engine.status(r.sid).stt_fallback  # sticky; the API returns it


def test_tts_failure_leaves_audio_null(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels, tts=FakeTTS(fail=True))
    r.start()
    turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    assert turn.audio_mp3 is None and turn.text  # the client speaks the text


def test_invalid_analysis_reasks_then_safe_default(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    r.llm.queue(AnswerAnalysis, '{"intent": "answer"}', "garbage")
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    analysis = r.state()["history"][-2].analysis
    assert len(r.llm.calls_for("analyze_answer")) == 3  # warm-up + 2 tries
    assert (analysis.ratings.correctness, analysis.assertiveness) == (3, 3)


def test_hook_not_in_transcript_reasks_then_falls_back(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))  # first topic
    bad = WrittenTurn(
        text="You said redis clusters scale. Why?", rephrase="r", key_points=["a", "b", "c"],
        concept="unique-concept", rung=2, difficulty=3, hook="redis clusters scale",
    )  # fmt: skip
    r.llm.queue(WrittenTurn, bad, bad)
    turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    last = r.state()["last_turn"]
    if last.move in ("DEEPEN", "PROBE", "LATERAL", "SCAFFOLD", "CHALLENGE", "CLARIFY_BACK"):
        assert (
            "hook must be a verbatim substring"
            in r.llm.calls_for("write_turn")[-1].messages[-1]["content"]
        )
        assert turn.text != bad.text and last.key_points == []  # fallback line


def test_unreadable_and_empty_answer(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    before = len(r.llm.calls_for("analyze_answer"))
    r.engine.send(r.sid, AnswerEvent(text="   "))  # empty -> dont_know, no LLM call
    assert len(r.llm.calls_for("analyze_answer")) == before
    assert r.state()["history"][-2].analysis.intent == "dont_know"


def test_extension_then_revisit_then_wrap(policy: PolicyConfig, levels: LevelsConfig) -> None:
    """C1: a strong candidate exhausts the agenda; extensions run, then a stretch revisit."""
    r = rig(policy, levels)
    r.start()
    r.llm.queue(AgendaDraft, AgendaDraft(topics=[]), AgendaDraft(topics=[]))  # empty extensions
    revisits = 0
    for _ in range(120):
        r.clock.tick(20)
        turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))
        if turn.done:  # the session is purged once the report is saved
            break
        decision = r.state()["decision"]
        revisits += bool(decision and decision.revisit)
    assert len(r.llm.calls_for("extend_agenda")) >= 1  # extension tried first
    assert revisits >= 1  # nothing added -> stretch revisit (C1)
    assert turn.done and r.reports[r.sid].header.duration_s <= 1800


def test_extension_adds_topics(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    n = len(r.state()["agenda"])
    for _ in range(n + 1):
        r.clock.tick(20)
        r.engine.send(r.sid, ControlEvent(action="skip"))
        if r.state().get("extensions_done"):
            break
    state = r.state()
    assert state["extensions_done"] == 1 and len(state["agenda"]) > n


def test_end_early_marks_the_report(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))
    turn = r.engine.end_early(r.sid)
    assert turn.done and r.reports[r.sid].header.ended_early  # C9


def test_background_report(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    from intvia.engine import InterviewEngine
    from intvia.providers import Providers

    reports: dict[str, Any] = {}
    eng = InterviewEngine(
        policy, levels, Providers(r.llm, r.stt, r.tts), clock=r.clock, on_report=reports.__setitem__
    )
    r.engine = eng
    r.start()
    assert eng.send(r.sid, ControlEvent(action="end")).done
    for _ in range(100):
        if r.sid in reports:
            break
        time.sleep(0.05)
    assert r.sid in reports


def test_mid_answer_silence_before_any_topic(policy: PolicyConfig, levels: LevelsConfig) -> None:
    r = rig(policy, levels)
    r.start()
    t = r.engine.send(r.sid, SilenceEvent(phase="pre_answer", seconds=10, rung=3))
    assert t.kind == "question"  # warm-up silence moves to the first topic
