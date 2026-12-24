"""Every route, status and error code in TDD §5 (TestClient + fake providers)."""

import base64
import io
import json
import zipfile
from typing import Any

import pytest

from api.tests.api_helpers import ANSWER, Api
from intvia.providers.base import ProviderError, Usage

BAD, BIG = "invalid_event", "audio_too_large"


def _code(r: object) -> str:
    return str(r.json()["error"]["code"])  # type: ignore[attr-defined]


def test_health_reports_quota(api: Api) -> None:
    r = api.client.get("/api/health")
    assert r.json() == {"status": "ok", "quota_remaining": 10000}


def test_create_runs_setup_in_background_then_ready(api: Api) -> None:
    r = api.create()
    assert r.status_code == 201 and r.json()["status"] == "preparing"
    sid = r.json()["session_id"]
    status = api.client.get(f"/api/sessions/{sid}").json()
    assert status.pop("opening_question") == api.svc.cfg.lines.greeting
    assert status == {"status": "ready", "remaining_s": 1800, "error_code": None, "warning": None}
    assert api.svc.quota.session_used(sid) > 0  # setup LLM calls are metered to the session


def _docx_without_text() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()


@pytest.mark.parametrize(
    ("kw", "status", "code"),
    [
        ({"data": b"MZ\x90\x00 renamed.exe"}, 415, "invalid_file_type"),
        ({"data": b"%PDF-" + b"0" * 5_242_880}, 413, "file_too_large"),
        ({"jd_text": "too short"}, 422, "jd_too_short"),
        ({"level": "cto"}, 422, "invalid_level"),
    ],
)
def test_create_validation(api: Api, kw: dict[str, Any], status: int, code: str) -> None:
    level = str(kw.pop("level", "sde1"))
    r = api.create(level=level, jd_name="sde1", **kw)
    assert (r.status_code, _code(r)) == (status, code)
    assert r.json()["error"]["message"]


def test_missing_fields_use_the_envelope(api: Api) -> None:
    r = api.client.post("/api/sessions", data={"level": "sde1"})
    assert (r.status_code, _code(r)) == (422, "invalid_event")


@pytest.mark.parametrize(
    ("kw", "code"),
    [
        ({"jd_name": "nurse"}, "unsupported_role"),
        ({"data": _docx_without_text()}, "resume_unreadable"),
    ],
)
def test_failed_setup(api: Api, kw: dict[str, object], code: str) -> None:
    sid = api.ready(**kw)
    status = api.client.get(f"/api/sessions/{sid}").json()
    assert (status["status"], status["error_code"]) == ("failed", code)


def test_per_ip_limits_use_the_first_forwarded_hop(api: Api) -> None:
    sid = api.ready(ip="2.2.2.2")
    assert _code(api.create(ip="2.2.2.2")) == "active_session_exists"
    assert api.create(ip="3.3.3.3").status_code == 201  # another client behind the same proxy
    api.client.delete(f"/api/sessions/{sid}")
    r = api.create(ip="2.2.2.2")
    assert (r.status_code, _code(r)) == (429, "ip_daily_limit")  # 1 per IP per day (C10)
    raw = {row.ip_hash for row in api.svc.store.all_sessions()}
    assert "2.2.2.2" not in raw and all(len(h) == 64 for h in raw)  # only hashes are stored


def test_quota_guard(api: Api) -> None:
    day = api.clock.now.date()
    api.svc.quota.add(day, None, Usage("llm", "x"), 7501)
    r = api.create()
    assert (r.status_code, _code(r)) == (429, "quota_exhausted")
    assert "05:30 IST" in r.json()["error"]["message"]


def test_start(api: Api) -> None:
    sid = api.ready()
    turn = api.client.post(f"/api/sessions/{sid}/start").json()
    assert turn["kind"] == "greeting" and turn["remaining_s"] == 1800 and not turn["done"]
    assert set(turn) == {"text", "audio_mp3_b64", "kind", "silence_plan", "remaining_s", "done"}
    assert api.client.get(f"/api/sessions/{sid}").json()["status"] == "in_progress"
    again = api.client.post(f"/api/sessions/{sid}/start")
    assert (again.status_code, _code(again)) == (409, "invalid_state")


@pytest.mark.parametrize("sid", ["4b3f7c1e-0000-4000-8000-000000000000", "not-a-uuid"])
def test_unknown_sessions_are_404(api: Api, sid: str) -> None:
    for r in (
        api.client.get(f"/api/sessions/{sid}"),
        api.client.post(f"/api/sessions/{sid}/start"),
        api.send(sid, type="control", action="repeat"),
        api.client.get(f"/api/sessions/{sid}/report"),
        api.client.delete(f"/api/sessions/{sid}"),
    ):
        assert (r.status_code, _code(r)) == (404, "session_not_found")


def test_answer_silence_and_control_events(api: Api) -> None:
    sid = api.started()
    timeline = {
        "question_end_ts": 1.0,
        "first_speech_ts": 3.0,
        "segments": [{"start_ts": 3, "end_ts": 20}],
    }
    r = api.send(sid, type="answer", transcript=ANSWER, timeline=json.dumps(timeline))
    body = r.json()
    assert (
        r.status_code == 200 and body["transcript"] == ANSWER and body["turn"]["kind"] == "question"
    )
    assert base64.b64decode(body["turn"]["audio_mp3_b64"])[:2] == b"\xff\xfb"  # TTS MP3
    nudge = api.send(sid, type="silence", phase="pre_answer", seconds="12", rung="1").json()
    assert nudge["turn"]["kind"] == "nudge" and nudge["transcript"] is None
    repeat = api.send(sid, type="control", action="repeat").json()
    assert repeat["turn"]["text"] == body["turn"]["text"]
    key_points = api.svc.engine._state(sid)[0]["history"][-1].turn.key_points
    assert key_points and not any(kp in r.text + json.dumps(repeat) for kp in key_points)  # FR-17


def test_audio_answer_and_stt_fallback(api: Api) -> None:
    sid = api.started()
    api.stt.text = "spoken answer about caching"
    r = api.send(
        sid, files={"audio": ("a.webm", b"\x1a\x45\xdf\xa3" * 100, "audio/webm")}, type="answer"
    )
    assert r.json()["transcript"] == "spoken answer about caching" and not r.json()["stt_fallback"]
    api.stt.fail = True
    r = api.send(sid, files={"audio": ("a.webm", b"x", "audio/webm")}, type="answer",
                 fallback_transcript="on-device words")  # fmt: skip
    assert r.json()["stt_fallback"] is True and r.json()["transcript"] == "on-device words"


def test_tts_quota_error_gives_null_audio(api: Api) -> None:
    sid = api.started()
    api.tts.fail = True
    r = api.send(sid, type="answer", transcript=ANSWER)
    assert r.status_code == 200 and r.json()["turn"]["audio_mp3_b64"] is None


@pytest.mark.parametrize(
    ("form", "files", "status", "code"),
    [
        ({"type": "silence", "phase": "pre_answer", "rung": "4", "seconds": "1"}, None, 422, BAD),
        ({"type": "answer", "timeline": "{not json"}, None, 422, BAD),
        ({"type": "video"}, None, 422, BAD),
        ({"type": "answer"}, {"image": ("f.png", b"\x89PNG", "image/png")}, 422, BAD),
        ({"type": "answer"}, {"audio": ("a.webm", b"0" * 5_242_881, "audio/webm")}, 413, BIG),
    ],
)  # fmt: skip
def test_invalid_events(
    api: Api, form: dict[str, str], files: object, status: int, code: str
) -> None:
    sid = api.started()
    r = api.send(sid, files=files, **form)
    assert (r.status_code, _code(r)) == (status, code)


def test_events_before_start_are_invalid_state(api: Api) -> None:
    sid = api.ready()
    r = api.send(sid, type="control", action="repeat")
    assert (r.status_code, _code(r)) == (409, "invalid_state")


def test_provider_outage_is_503(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    sid = api.started()

    def down(*_: object) -> None:
        raise ProviderError("down")

    monkeypatch.setattr(api.svc.engine, "send", down)
    r = api.send(sid, type="control", action="skip")
    assert (r.status_code, _code(r)) == (503, "provider_unavailable")


def test_report_202_then_200_then_delete(api: Api) -> None:
    sid = api.started()
    api.send(sid, type="answer", transcript=ANSWER)
    api.svc.store.update(sid, status="reporting")  # as if the report were still being written
    r = api.client.get(f"/api/sessions/{sid}/report")
    assert (r.status_code, r.json()) == (202, {"status": "reporting"})
    api.svc.store.update(sid, status="in_progress")
    end = api.send(sid, type="control", action="end").json()
    assert end["done"] and end["turn"]["kind"] == "closing"
    report = api.client.get(f"/api/sessions/{sid}/report").json()
    assert report["header"]["level"] == "sde1" and "created_at" in report and "expires_at" in report
    assert api.client.get(f"/api/sessions/{sid}").json()["status"] == "done"
    assert api.client.delete(f"/api/sessions/{sid}").status_code == 204
    assert api.client.get(f"/api/sessions/{sid}/report").status_code == 404


def test_recovery_after_lost_response(api: Api) -> None:
    key = "9f25e44a-b2ff-48e8-b051-a42ec7d00045"
    assert api.create(recovery_id=key).json()["session_id"] == key
    assert api.client.get(f"/api/sessions/{key}").json()["opening_question"]
    assert api.create(recovery_id=key).json() == {"session_id": key, "status": "ready"}
    row = api.svc.store.get(key)
    assert row and api.svc.store.started_today(row.ip_hash, row.created_at.date()) == 1
    assert len(api.svc.store.all_sessions()) == 1
