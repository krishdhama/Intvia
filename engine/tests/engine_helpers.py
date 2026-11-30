"""Builders for engine tests: fake providers, a hand-moved clock, sample inputs."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.engine import InterviewEngine
from intvia.providers import Providers
from intvia.providers.fake_brain import fake_llm
from intvia.providers.fakes import FakeSTT, FakeTTS, ScriptedLLM
from intvia.records import Report

SAMPLES = Path(__file__).resolve().parents[2] / "samples"
ANSWER = (
    "I built the checkout API in Python on Postgres with 120 ms p95 and cached receipts in "
    "Redis for 5 minutes because reads dominated, and I measured it with load tests."
)


def resume(level: str = "sde1", ext: str = "pdf") -> bytes:
    return (SAMPLES / f"resume_{level}.{ext}").read_bytes()


def jd(name: str = "sde1") -> str:
    return (SAMPLES / f"jd_{name}.txt").read_text(encoding="utf-8")


@dataclass
class Clock:
    now: datetime = field(default_factory=lambda: datetime(2026, 11, 28, 10, tzinfo=UTC))

    def __call__(self) -> datetime:
        return self.now

    def tick(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@dataclass
class Rig:
    engine: InterviewEngine
    llm: ScriptedLLM
    stt: FakeSTT
    tts: FakeTTS
    clock: Clock
    reports: dict[str, Report]
    sid: str = field(default_factory=lambda: str(uuid.uuid4()))

    def start(self, level: str = "sde1", jd_name: str | None = None, **kw: Any) -> Any:
        turn = self.engine.start(
            resume(level), "resume.pdf", jd(jd_name or level), level, session_id=self.sid, **kw
        )
        self.engine.begin(self.sid)
        return turn

    def state(self) -> Any:
        return self.engine.graph.get_state(self.engine._cfg(self.sid)).values


def rig(
    policy: PolicyConfig,
    levels: LevelsConfig,
    *,
    stt: FakeSTT | None = None,
    tts: FakeTTS | None = None,
    **kw: Any,
) -> Rig:
    llm = fake_llm(policy, levels)
    stt = stt or FakeSTT()
    tts = tts or FakeTTS()
    clock = Clock()
    reports: dict[str, Report] = {}
    engine = InterviewEngine(
        policy,
        levels,
        Providers(llm, stt, tts),
        clock=clock,
        on_report=reports.__setitem__,
        background=False,
        **kw,
    )
    return Rig(engine, llm, stt, tts, clock, reports)
