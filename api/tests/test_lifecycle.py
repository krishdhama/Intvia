"""Resume window, partial reports, cleanup, CORS, logging and the OpenAPI export."""

import io
import json
import logging
from datetime import timedelta

from api import logs
from api.cleanup import run_cleanup
from api.export_openapi import OUT, spec
from api.tests.api_helpers import ANSWER, Api


def test_disconnect_resume_within_10_minutes(api: Api) -> None:
    sid = api.started()
    api.clock.tick(9 * 60)  # a reload or a network blip: still inside the window
    r = api.send(sid, type="control", action="repeat")
    assert r.status_code == 200 and r.json()["turn"]["kind"] == "greeting"


def test_expired_after_10_minutes_without_events(api: Api) -> None:
    sid = api.started()
    api.clock.tick(10 * 60 + 1)
    r = api.send(sid, type="answer", transcript=ANSWER)
    assert (r.status_code, r.json()["error"]["code"]) == (410, "session_expired")
    status = api.client.get(f"/api/sessions/{sid}").json()
    assert (status["status"], status["error_code"]) == ("failed", "session_expired")


def test_partial_report_after_five_scored_answers(api: Api) -> None:
    sid = api.started()
    for _ in range(7):
        api.clock.tick(30)
        api.send(sid, type="answer", transcript=ANSWER)
    assert api.svc.engine.status(sid).scored_answers >= 5
    api.clock.tick(11 * 60)
    assert api.send(sid, type="control", action="repeat").status_code == 410
    report = api.client.get(f"/api/sessions/{sid}/report").json()
    assert report["header"]["ended_early"] is True  # C9 "Interview ended early"


def test_cleanup_expires_deletes_and_prunes(api: Api) -> None:
    waiting = api.ready(ip="5.5.5.5")
    finished = api.started(ip="6.6.6.6")
    api.send(finished, type="control", action="end")
    api.clock.tick(11 * 60)
    assert run_cleanup(api.svc)["sessions_expired"] == 1  # the never-started session
    assert getattr(api.svc.store.get(waiting), "status", None) == "failed"
    api.clock.tick(3601)
    run_cleanup(api.svc)
    assert api.svc.store.get(waiting) is None  # failed sessions go after 1 h
    api.clock.tick(24 * 3600)
    assert run_cleanup(api.svc)["reports_deleted"] == 1  # FR-43: 24 h retention
    assert api.client.get(f"/api/sessions/{finished}/report").status_code == 404
    assert getattr(api.svc.store, "ip_days", None) == {}  # old day counters pruned


def test_cors_allow_list(api: Api) -> None:
    ok = api.client.get("/api/health", headers={"origin": "http://localhost:5173"})
    bad = api.client.get("/api/health", headers={"origin": "https://evil.example"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in bad.headers


def test_logs_never_carry_content() -> None:
    stream = io.StringIO()
    handler = logs.setup("INFO")
    handler.setStream(stream)
    logging.getLogger("intvia.engine").info(
        "turn",
        extra={"session_id": "s1", "move": "DEEPEN", "transcript": "my secret answer",
               "resume_text": "Jane Doe", "ip": "1.2.3.4", "audio": b"xx"},
    )  # fmt: skip
    logging.getLogger("api.routes").warning("User said: my secret answer")
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert lines[0] == {"event": "turn", "level": "INFO", "logger": "intvia.engine",
                        "session_id": "s1", "move": "DEEPEN"}  # fmt: skip
    assert lines[1]["event"] == "log" and "secret" not in stream.getvalue()


def test_openapi_export_is_current() -> None:
    assert OUT.read_text(encoding="utf-8") == spec(), "run: uv run python -m api.export_openapi"


def test_remaining_time_comes_from_the_engine(api: Api) -> None:
    sid = api.started()
    api.clock.tick(timedelta(minutes=5).total_seconds())
    assert api.client.get(f"/api/sessions/{sid}").json()["remaining_s"] == 1500


def test_services_from_env_in_memory_and_cleanup_on_startup() -> None:
    from fastapi.testclient import TestClient

    from api.app import create_app
    from api.services import services_from_env
    from intvia.config.loader import Settings

    settings = Settings(
        _env_file=None,
        database_url=None,
        llm_provider="fake",
        stt_provider="fake",
        tts_provider="fake",
        allowed_origins="https://a.example, http://localhost:5173",
    )
    svc = services_from_env(settings)
    assert svc.origins == ["https://a.example", "http://localhost:5173"]
    with TestClient(create_app(svc)) as client:  # lifespan starts the cleanup loop
        assert client.get("/api/health").status_code == 200
