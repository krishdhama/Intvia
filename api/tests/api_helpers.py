"""TestClient against the real app with fake providers, an in-memory store and a hand clock."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from engine_helpers import ANSWER, Clock, jd, resume
from fastapi.testclient import TestClient

from api.app import create_app
from api.services import Services, make_services
from intvia.config.loader import load_levels, load_policy
from intvia.providers import Providers
from intvia.providers.fake_brain import fake_llm
from intvia.providers.fakes import FakeSTT, FakeTTS

__all__ = ["ANSWER", "Api", "make_api"]


@dataclass
class Api:
    client: TestClient
    svc: Services
    clock: Clock
    stt: FakeSTT
    tts: FakeTTS

    def create(
        self, level: str = "sde1", jd_name: str | None = None, ip: str = "1.1.1.1", **kw: Any
    ) -> Any:
        sample = level if level in ("intern", "sde1", "sde2") else "sde1"
        files = {"resume": ("cv.pdf", kw.pop("data", resume(sample)), "application/pdf")}
        form = {"job_description": kw.pop("jd_text", jd(jd_name or level)), "level": level}
        if "recovery_id" in kw:
            form["recovery_id"] = kw["recovery_id"]
        headers = {"x-forwarded-for": f"{ip}, 10.0.0.1"}
        return self.client.post("/api/sessions", files=files, data=form, headers=headers)

    def ready(self, **kw: Any) -> str:
        r = self.create(**kw)
        assert r.status_code == 201, r.text
        return str(r.json()["session_id"])

    def started(self, **kw: Any) -> str:
        sid = self.ready(**kw)
        assert self.client.post(f"/api/sessions/{sid}/start").status_code == 200
        return sid

    def send(self, sid: str, files: Any = None, **form: Any) -> Any:
        return self.client.post(f"/api/sessions/{sid}/events", data=form, files=files)


def make_api() -> Iterator[Api]:
    cfg, levels = load_policy(), load_levels()
    clock = Clock()
    stt, tts = FakeSTT(), FakeTTS()
    svc = make_services(
        lambda sink: Providers(fake_llm(cfg, levels, on_usage=sink), stt, tts),
        cfg=cfg,
        levels=levels,
        clock=clock,
        salt="test-salt",
        engine_kw={"background": False},
    )
    with TestClient(create_app(svc, run_cleanup_task=False)) as client:
        yield Api(client, svc, clock, stt, tts)
