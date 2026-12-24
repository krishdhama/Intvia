"""Routes under /api (TDD §5). Thin: validation, limits and mapping to the engine."""

import base64
import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, File, Form, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from api.cleanup import refresh
from api.errors import ApiError
from api.limits import check_ip, client_ip, ip_hash
from api.services import Services, current_session
from api.store import SessionRow
from intvia.documents import sniff
from intvia.engine import EVENT, InvalidState, SessionNotFound, SetupError
from intvia.events import AnswerEvent, Turn
from intvia.logic.validate import check_setup
from intvia.providers.base import ProviderError
from intvia.quota import QuotaError, guard, quota_day

log = logging.getLogger("api.routes")
router = APIRouter(prefix="/api")
EVENT_FIELDS = {"type", "transcript", "fallback_transcript", "timeline", "body_metrics", "phase",
                "seconds", "rung", "action", "audio"}  # fmt: skip


def svc_of(request: Request) -> Services:
    svc: Services = request.app.state.services
    return svc


def turn_json(turn: Turn) -> dict[str, Any]:
    """Public turn; audio as standard base64 (`audio_mp3_b64`). Never key points (FR-17)."""
    return {
        "text": turn.text,
        "audio_mp3_b64": base64.b64encode(turn.audio_mp3).decode() if turn.audio_mp3 else None,
        "kind": turn.kind,
        "silence_plan": turn.silence_plan.model_dump() if turn.silence_plan else None,
        "remaining_s": turn.remaining_s,
        "done": turn.done,
    }


def checked(svc: Services, session_id: str) -> tuple[SessionRow, bool]:
    """The session after the 10-minute rule, and whether it expired (partial report or
    failure). 404 for unknown or malformed ids."""
    try:
        uuid.UUID(session_id)
    except ValueError:
        raise ApiError("session_not_found") from None
    row = svc.store.get(session_id)
    if row is None:
        raise ApiError("session_not_found")
    after = refresh(svc, row)
    return after, after.status != row.status or after.error_code == "session_expired"


def session(svc: Services, session_id: str) -> SessionRow:
    return checked(svc, session_id)[0]


async def call(svc: Services, session_id: str, fn: Any, *args: Any) -> Any:
    """Run a blocking engine call in the threadpool, attributed to the session's quota."""

    def run() -> Any:
        token = current_session.set(session_id)
        try:
            return fn(*args)
        finally:
            current_session.reset(token)

    return await run_in_threadpool(run)


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    return {"status": "ok", "quota_remaining": int(svc_of(request).quota_left())}


def _setup(svc: Services, session_id: str, data: bytes, jd: str, level: str) -> None:
    token = current_session.set(session_id)
    try:
        svc.engine.start(data, "resume", jd, level, session_id=session_id)
        warning = svc.engine.status(session_id).warning
        svc.store.update(session_id, status="ready", warning=warning, last_event_at=svc.clock())
    except SetupError as exc:
        svc.store.update(session_id, status="failed", error_code=exc.code)
    except Exception:  # provider outages and anything unexpected fail setup, never the worker
        log.exception("setup_failed", extra={"session_id": session_id})
        svc.store.update(session_id, status="failed", error_code="provider_unavailable")
    finally:
        current_session.reset(token)
        del data  # resume bytes live in request memory only (TDD §7)


@router.post("/sessions", status_code=201)
async def create_session(
    request: Request,
    background: BackgroundTasks,
    resume: UploadFile = File(...),
    job_description: str = Form(...),
    level: str = Form(...),
    recovery_id: uuid.UUID | None = Form(None),
) -> dict[str, str]:
    svc = svc_of(request)
    errors = check_setup(job_description, level, svc.cfg)
    if errors:
        raise ApiError(errors[0])
    limit = svc.cfg.uploads.max_resume_bytes
    data = await resume.read(limit + 1)  # never read more than the cap
    if len(data) > limit:
        raise ApiError("file_too_large")
    if sniff(data) is None:  # magic bytes, not the file name or content type
        raise ApiError("invalid_file_type")
    now = svc.clock()
    day = quota_day(now, svc.cfg.quota.reset_utc_hour)
    hashed = ip_hash(client_ip(request), svc.salt, day)
    if recovery_id is not None and recovery_id.version != 4:
        raise ApiError("invalid_event")
    sid = str(recovery_id or uuid.uuid4())
    if recovery_id is not None:
        existing = svc.store.get(sid)
        if existing is not None:
            return {"session_id": existing.id, "status": existing.status}
    check_ip(svc.store, hashed, day, svc.cfg.quota)
    try:
        guard(svc.quota_left(), svc.cfg.quota)
    except QuotaError:
        raise ApiError("quota_exhausted") from None
    row = SessionRow(id=sid, ip_hash=hashed, level=level, status="preparing", created_at=now)
    if not svc.store.reserve_start(row, day):
        return {"session_id": sid, "status": session(svc, sid).status}
    background.add_task(_setup, svc, sid, data, job_description, level)
    return {"session_id": sid, "status": "preparing"}


@router.get("/sessions/{session_id}")
def get_session(request: Request, session_id: str) -> dict[str, Any]:
    svc = svc_of(request)
    row = session(svc, session_id)
    left = svc.cfg.interview.duration_s
    if row.status == "in_progress":
        left = svc.engine.status(session_id).remaining_s
    return {
        "opening_question": svc.cfg.lines.greeting
        if row.status in ("preparing", "ready")
        else None,
        "status": row.status,
        "remaining_s": left,
        "error_code": row.error_code,
        "warning": row.warning,
    }


@router.get("/sessions/{session_id}/turn")
async def current_turn(request: Request, session_id: str) -> dict[str, Any]:
    svc = svc_of(request)
    async with svc.lock(session_id):
        row, expired = checked(svc, session_id)
        if expired:
            raise ApiError("session_expired")
        if row.status != "in_progress":
            raise ApiError("invalid_state")
        return turn_json(await call(svc, session_id, svc.engine.current_turn, session_id))


@router.post("/sessions/{session_id}/start")
async def start(request: Request, session_id: str) -> dict[str, Any]:
    svc = svc_of(request)
    row, expired = checked(svc, session_id)
    if expired:
        raise ApiError("session_expired")
    if row.status != "ready":
        raise ApiError("invalid_state")
    svc.engine.begin(session_id)  # C11: the 30-minute clock starts now
    now = svc.clock()
    svc.store.update(session_id, status="in_progress", started_at=now, last_event_at=now)
    return turn_json(svc.engine.current_turn(session_id))


async def _event(request: Request, svc: Services) -> Any:
    form = await request.form()
    if set(form) - EVENT_FIELDS:
        raise ApiError("invalid_event")  # unknown fields, e.g. an image upload (FR-41)
    fields: dict[str, Any] = {k: v for k, v in form.items() if not hasattr(v, "read")}
    audio = form.get("audio")
    if audio is not None and hasattr(audio, "read"):
        data = await audio.read(svc.max_answer_bytes + 1)
        if len(data) > svc.max_answer_bytes:
            raise ApiError("audio_too_large")
        fields["audio"] = data
    try:
        for key in ("timeline", "body_metrics"):
            if key in fields:
                fields[key] = json.loads(fields[key])
        if "rung" in fields:  # multipart sends text; Literal[1, 2, 3] needs an int
            fields["rung"] = int(fields["rung"])
        if "seconds" in fields:
            fields["seconds"] = float(fields["seconds"])
        if fields.get("type") == "answer":
            fields["text"] = fields.pop("transcript", None)
            fields["fallback_text"] = fields.pop("fallback_transcript", None)
        return EVENT.validate_python(fields)
    except (ValidationError, ValueError):
        raise ApiError("invalid_event") from None


@router.post("/sessions/{session_id}/events")
async def events(request: Request, session_id: str) -> dict[str, Any]:
    svc = svc_of(request)
    async with svc.lock(session_id):  # one event at a time per session
        row, expired = checked(svc, session_id)
        if expired:
            raise ApiError("session_expired")
        if row.status != "in_progress":
            raise ApiError("invalid_state")
        event = await _event(request, svc)
        try:
            turn: Turn = await call(svc, session_id, svc.engine.send, session_id, event)
        except InvalidState:
            raise ApiError("invalid_state") from None
        except SessionNotFound:
            raise ApiError("session_not_found") from None
        except ProviderError:
            raise ApiError("provider_unavailable") from None
        now = svc.clock()
        transcript, fallback = None, False
        if svc.store.get(session_id) is not None and not turn.done:
            info = svc.engine.status(session_id)
            transcript = info.last_transcript if isinstance(event, AnswerEvent) else None
            fallback = info.stt_fallback
        current = svc.store.get(session_id)
        if current is not None and current.status == "in_progress":
            done = {"status": "reporting", "ended_at": now} if turn.done else {}
            svc.store.update(session_id, last_event_at=now, **done)
        return {"transcript": transcript, "turn": turn_json(turn), "remaining_s": turn.remaining_s,
                "done": turn.done, "stt_fallback": fallback}  # fmt: skip


@router.get("/sessions/{session_id}/report", response_model=None)
def report(request: Request, session_id: str) -> Any:
    svc = svc_of(request)
    row = session(svc, session_id)
    stored = svc.store.get_report(session_id)
    if stored is not None and stored.expires_at >= svc.clock():
        return {**stored.report, "created_at": stored.created_at.isoformat(),
                "expires_at": stored.expires_at.isoformat()}  # fmt: skip
    if row.status == "reporting":
        return JSONResponse({"status": "reporting"}, status_code=202)
    raise ApiError("session_not_found")


@router.delete("/sessions/{session_id}", status_code=204)
def delete(request: Request, session_id: str) -> Response:
    svc = svc_of(request)
    session(svc, session_id)
    svc.engine.delete(session_id)
    svc.store.delete(session_id)  # report and turn_audio cascade (FR-44)
    return Response(status_code=204)
