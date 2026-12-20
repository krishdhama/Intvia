"""Tier 1 simulator in CI: personas behave as specified on fakes (TDD §10). Zero neurons."""

import pytest

from intvia.config.models import LevelsConfig, PolicyConfig
from simulator.metrics import check_run, summary_table
from simulator.personas import PERSONAS, Candidate, analyze
from simulator.run import simulate


@pytest.mark.parametrize(
    ("persona", "level"),
    [("strong", "sde1"), ("silent", "sde1"), ("confidently_wrong", "sde2"), ("rambling", "intern"),
     ("nervous", "intern"), ("average", "sde2")],
)  # fmt: skip
def test_persona_passes_offline_checks(
    persona: str, level: str, policy: PolicyConfig, levels: LevelsConfig
) -> None:
    result = check_run(simulate(persona, level, policy, levels), policy)
    assert result.ok, (result.checks, result.numbers)


def test_strong_is_still_interviewed_at_minute_27(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    run = simulate("strong", "sde2", policy, levels)
    result = check_run(run, policy)
    assert result.checks["interviewing_at_27_min"] and result.checks["rung3_on_2_topics"]
    assert result.numbers["max_difficulty"] == 5  # rose to the top of the sde2 band


def test_known_gap_nervous_cannot_deepen_at_sde2(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    """Pinned finding for the owner (P4-REPORT §3): with C ~ 0.4, P = 0.6K + 0.4C stays
    below strong_p 0.75 unless K ~ 1, so a nervous but correct sde2 candidate never DEEPENs."""
    result = check_run(simulate("nervous", "sde2", policy, levels), policy)
    assert result.checks["deepen_when_correct"] is False


def test_candidate_is_deterministic_and_silence_climbs() -> None:
    a, b = Candidate(PERSONAS["average"], 3), Candidate(PERSONAS["average"], 3)
    assert a.answer(3, 2) == b.answer(3, 2)
    silent = Candidate(PERSONAS["silent"], 1)
    silent.silence_rung = 1  # mid-ladder: next events are rung 2 then 3, then fresh
    rungs = [getattr(silent.respond(3, 2, warmup=False), "rung", None) for _ in range(2)]
    assert rungs == [2, 3] and silent.silence_rung == 0


def test_analyze_reads_the_marker_and_falls_back() -> None:
    text = Candidate(PERSONAS["strong"], 1).answer(3, 2).text or ""
    out = analyze(text, ["a", "b", "c", "d"])
    assert out.assertiveness == 5 and out.specificity == 5 and len(out.key_points_covered) >= 3
    plain = analyze("I don't know", ["a"])
    assert plain.intent == "dont_know"


def test_summary_table_lists_failures(policy: PolicyConfig, levels: LevelsConfig) -> None:
    result = check_run(simulate("nervous", "sde2", policy, levels), policy)
    assert "deepen_when_correct" in summary_table([result])
