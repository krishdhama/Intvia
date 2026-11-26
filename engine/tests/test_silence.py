from typing import Literal

import pytest

from intvia.config.models import PolicyConfig
from intvia.logic import silence

NUDGE1 = "Take your time; thinking out loud is fine."
MOVE_ON = "No problem, let's look at something else."


@pytest.mark.parametrize(
    ("difficulty", "seconds"), [(1, 8), (2, 10), (3, 12), (4, 14), (5, 16), (6, 16)]
)
def test_think_time_table(policy: PolicyConfig, difficulty: int, seconds: float) -> None:
    assert silence.think_time(difficulty, policy.silence) == seconds


def test_build_plan_takes_everything_from_config(policy: PolicyConfig) -> None:
    plan = silence.build_plan(3, "What does a cache store?", policy)
    assert plan.think_time_s == 12
    assert plan.nudge1_text == NUDGE1
    assert plan.nudge2_text == "What does a cache store?"
    assert plan.move_on_text == MOVE_ON
    assert (plan.nudge_gap_s, plan.midanswer_backchannel_s) == (12, 5)
    assert (plan.end_of_turn_pause_s, plan.eot_check_s, plan.max_answer_s) == (2.5, 1.5, 180)


@pytest.mark.parametrize(("rung", "line"), [(1, NUDGE1), (2, "Rephrased question?"), (3, MOVE_ON)])
def test_nudge_line_per_rung(policy: PolicyConfig, rung: Literal[1, 2, 3], line: str) -> None:
    plan = silence.build_plan(2, "Rephrased question?", policy)
    assert silence.nudge_line(plan, rung) == line
