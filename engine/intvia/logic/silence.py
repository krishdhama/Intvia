"""Silence plan per question (TDD §3.8)."""

from typing import Literal

from intvia.config.models import PolicyConfig, SilenceCfg
from intvia.events import SilencePlan


def think_time(difficulty: int, cfg: SilenceCfg) -> float:
    """6 + 2·difficulty seconds, capped at 16: 8/10/12/14/16 for difficulty 1-5."""
    return min(cfg.think_base_s + cfg.think_per_difficulty_s * difficulty, cfg.think_max_s)


def build_plan(difficulty: int, rephrase: str, cfg: PolicyConfig) -> SilencePlan:
    s = cfg.silence
    return SilencePlan(
        think_time_s=think_time(difficulty, s),
        nudge1_text=cfg.lines.nudge1,
        nudge2_text=rephrase,
        move_on_text=cfg.lines.move_on,
        nudge_gap_s=s.nudge_gap_s,
        midanswer_backchannel_s=s.midanswer_backchannel_s,
        end_of_turn_pause_s=s.end_of_turn_pause_s,
        eot_check_s=s.eot_check_s,
        max_answer_s=cfg.interview.max_answer_s,
    )


def nudge_line(plan: SilencePlan, rung: Literal[1, 2, 3]) -> str:
    """What the interviewer says at each pre-answer silence rung."""
    return {1: plan.nudge1_text, 2: plan.nudge2_text, 3: plan.move_on_text}[rung]
