"""Builders shared by the policy tests."""

from typing import Any

from intvia.config.models import LevelName, LevelsConfig, PolicyConfig
from intvia.logic import policy
from intvia.logic.policy import Decision, Event, PolicyContext
from intvia.schemas import Signals, Topic, TopicState

AGENDA = [
    Topic(name="caching", source="both", priority=1, entry_rung=2, budget_s=300),
    Topic(name="hashing", source="jd", priority=2, entry_rung=1, budget_s=240),
    Topic(name="project_x", source="resume", priority=3, entry_rung=1, budget_s=240),
    Topic(name="testing", source="jd", priority=4, entry_rung=1, budget_s=240),
    Topic(name="git", source="jd", priority=5, entry_rung=1, budget_s=240),
]


def sig(K: float = 0.6, C: float = 0.6, P: float = 0.6, S: float = 0.6) -> Signals:
    return Signals(K=K, A=0.5, F=0.5, L=0.5, S=S, C=C, P=P)


def make_ctx(
    level: LevelName = "sde1",
    remaining: int = 1200,
    current: str | None = "caching",
    agenda: list[Topic] | None = None,
    states: dict[str, TopicState] | None = None,
    extensions: int = 0,
    **current_state: Any,
) -> PolicyContext:
    """By default `caching` is active with one scored answer (EMA 0.6, rung 2)."""
    agenda = AGENDA if agenda is None else agenda
    if states is None:
        states = {t.name: TopicState(rung=t.entry_rung) for t in agenda}
        if current is not None:
            fields: dict[str, Any] = {
                "rung": 2, "status": "active", "turns": 1, "scored": 1, "score_ema": 0.6,
            }  # fmt: skip
            states[current] = TopicState(**(fields | current_state))
    return PolicyContext(
        level=level,
        remaining_s=remaining,
        current_topic=current,
        agenda=agenda,
        topic_states=states,
        extensions_done=extensions,
    )


def decide(
    ctx: PolicyContext, event: Event, policy_cfg: PolicyConfig, levels: LevelsConfig
) -> Decision:
    return policy.choose_move(ctx, event, policy_cfg, levels.levels[ctx.level])
