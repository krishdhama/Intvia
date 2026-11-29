"""Offline checks per persona (TDD §10 table; build prompt §9). Pure functions over a Run."""

from dataclasses import dataclass, field
from typing import Any

from intvia.config.models import PolicyConfig
from simulator.run import Run

MINUTE_27_S = 27 * 60


@dataclass
class Result:
    persona: str
    level: str
    checks: dict[str, bool] = field(default_factory=dict)
    numbers: dict[str, float] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(self.checks.values())


def mean_p(exchanges: list[Any]) -> float:
    return sum(e.signals.P for e in exchanges) / len(exchanges) if exchanges else 0.0


def settles(scored: list[Any], run: Run, cfg: PolicyConfig) -> bool:
    """Mean P of the last 8 answers sits in the controller's band (0.55-0.70), or difficulty
    is pinned at the level's band edge in the right direction (nothing more it can do)."""
    if not scored:
        return False
    m = round(mean_p(scored[-8:]), 9)
    d = cfg.difficulty
    if d.lower_below_mean_p <= m <= d.raise_above_mean_p:
        return True
    last = next((s.difficulty for s in reversed(run.steps) if s.difficulty), 0)
    return last == (run.band[1] if m > d.raise_above_mean_p else run.band[0])


def check_run(run: Run, cfg: PolicyConfig) -> Result:
    res = Result(run.persona, run.level)
    history = run.final.get("history", [])
    states = run.final.get("topic_states", {})
    scored = [e for e in history if e.signals is not None and (e.scored or e.no_answer)]
    success = sum(e.signals.P >= cfg.metrics.success_p for e in scored) / max(1, len(scored))
    concepts = [e.turn.concept for e in history if e.turn.concept]
    moves = [s.move for s in run.steps]
    end_s = run.steps[-1].elapsed_s if run.steps else 0
    res.numbers = {
        "answers": len(scored),
        "success_rate": round(success, 2),
        "end_min": round(end_s / 60, 1),
        "challenges": moves.count("CHALLENGE"),
        "max_difficulty": max((s.difficulty for s in run.steps), default=0),
    }
    # Every persona (TDD §10 "all").
    res.checks["report_valid"] = run.report is not None
    res.checks["no_repeated_concept"] = len(concepts) == len(set(concepts))
    # No new question after 30:00; a running answer may finish until 32:00 (TDD §3.7).
    questions = [s.elapsed_s for s in run.steps if s.kind in ("question", "follow_up", "bridge")]
    res.checks["ends_by_30_00"] = (
        max(questions, default=0) <= cfg.interview.duration_s
        and end_s <= cfg.interview.duration_s + cfg.interview.overrun_max_s
    )
    res.checks["mean_p_settles"] = settles(scored, run, cfg)
    res.numbers["mean_p_last8"] = round(mean_p(scored[-8:]), 2)
    # Persona-specific checks.
    if run.persona == "silent":
        kinds = [s.kind for s in run.steps]
        res.checks["ladder_nudge_nudge_switch"] = any(
            kinds[i : i + 3] == ["nudge", "nudge", "bridge"] for i in range(len(kinds) - 2)
        )
        res.checks["topic_marked_struggling"] = any(
            t.status == "struggling" for t in states.values()
        )
    if run.persona == "strong":
        deep = [n for n, t in states.items() if t.deepest_rung >= 3]
        first = run.steps[0].difficulty if run.steps else 0
        res.checks["rung3_on_2_topics"] = len(deep) >= 2
        res.checks["difficulty_rises"] = res.numbers["max_difficulty"] > first
        res.checks["interviewing_at_27_min"] = any(
            s.elapsed_s >= MINUTE_27_S and s.kind != "closing" for s in run.steps
        )
    if run.persona == "confidently_wrong":
        res.checks["at_least_one_challenge"] = res.numbers["challenges"] >= 1
    if run.persona == "rambling":
        res.checks["probe_or_lateral_used"] = "PROBE" in moves or "LATERAL" in moves
    if run.persona == "nervous":
        res.checks["deepen_when_correct"] = "DEEPEN" in moves
    return res


def summary_table(results: list[Result]) -> str:
    lines = ["| persona | level | answers | mean P (last 8) | success (P>=0.6) | max diff. | end (min) | CHALLENGE | failed checks |",
             "|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for r in results:
        failed = ", ".join(k for k, ok in r.checks.items() if not ok) or "none"
        n = r.numbers
        lines.append(
            f"| {r.persona} | {r.level} | {n['answers']:.0f} | {n['mean_p_last8']:.2f} | "
            f"{n['success_rate']:.2f} | {n['max_difficulty']:.0f} | {n['end_min']} | "
            f"{n['challenges']:.0f} | {failed} |"
        )
    return "\n".join(lines)
