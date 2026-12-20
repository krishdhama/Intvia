"""Run personas x levels offline and print the checks (TDD §10).

uv run python -m simulator.run            (from engine/; or: uv run python engine/simulator/run.py)
"""

import sys
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

if __package__ in (None, ""):  # run as a script: make `simulator` importable
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from intvia.config.loader import load_levels, load_policy
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.engine import InterviewEngine
from intvia.events import AnswerEvent, SilenceEvent
from intvia.providers import Providers
from intvia.providers.fake_brain import fake_llm
from intvia.providers.fakes import FakeSTT, FakeTTS
from intvia.records import Report
from simulator.personas import PERSONAS, Candidate, analyze

ENGINE_OVERHEAD_S = 6.0  # STT + two LLM calls + TTS per answered turn (NFR-01 target)
LEVELS = ("intern", "sde1", "sde2")


@dataclass
class Step:
    elapsed_s: float
    kind: str
    move: str | None
    topic: str | None
    rung: int
    difficulty: int


@dataclass
class Run:
    persona: str
    level: str
    band: tuple[int, int] = (1, 5)  # the level's difficulty band
    steps: list[Step] = field(default_factory=list)
    final: dict[str, Any] = field(default_factory=dict)  # graph state just before the purge
    report: Report | None = None


def simulate(
    persona: str, level: str, cfg: PolicyConfig, levels: LevelsConfig, seed: int = 7
) -> Run:
    now = [datetime(2026, 11, 29, 9, tzinfo=UTC)]
    run = Run(persona, level, levels.levels[level].band)  # type: ignore[index]

    def keep(session_id: str, report: Report) -> None:
        run.report = report
        run.final = dict(engine.graph.get_state(engine._cfg(session_id)).values)

    engine = InterviewEngine(
        cfg,
        levels,
        Providers(fake_llm(cfg, levels, analyze=analyze), FakeSTT(), FakeTTS()),
        clock=lambda: now[0],
        on_report=keep,
        background=False,
    )
    sid = str(uuid.uuid4())
    samples = Path(__file__).resolve().parents[2] / "samples"
    resume = (samples / f"resume_{level}.pdf").read_bytes()
    jd = (samples / f"jd_{level}.txt").read_text(encoding="utf-8")
    engine.start(resume, "resume.pdf", jd, level, session_id=sid)
    engine.begin(sid)
    cand = Candidate(PERSONAS[persona], seed)
    t0 = now[0]
    for _ in range(400):
        state = engine.graph.get_state(engine._cfg(sid)).values
        turn = state["last_turn"]
        event = cand.respond(state["difficulty"], max(1, turn.rung), warmup=turn.kind == "greeting")
        if isinstance(event, AnswerEvent):
            tl = event.timeline
            spoken = tl.segments[-1].end_ts if tl and tl.segments else 30.0
            now[0] += timedelta(seconds=min(spoken, cfg.interview.max_answer_s) + ENGINE_OVERHEAD_S)
        else:
            plan = turn.silence_plan
            assert isinstance(event, SilenceEvent)
            wait = plan.think_time_s if (plan and event.rung == 1) else cfg.silence.nudge_gap_s
            now[0] += timedelta(seconds=wait + 1)
        out = engine.send(sid, event)
        if out.done:
            run.steps.append(Step((now[0] - t0).total_seconds(), out.kind, "WRAP", None, 0, 0))
            break
        s = engine.graph.get_state(engine._cfg(sid)).values
        lt = s["last_turn"]
        run.steps.append(
            Step(
                (now[0] - t0).total_seconds(), out.kind, lt.move, lt.topic, lt.rung, s["difficulty"]
            )
        )
    return run


def main() -> int:
    from simulator.metrics import check_run, summary_table

    cfg, levels = load_policy(), load_levels()
    results = [check_run(simulate(p, lvl, cfg, levels), cfg) for p in PERSONAS for lvl in LEVELS]
    print(summary_table(results))
    failed = [r for r in results if not r.ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} runs pass every offline check.")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
