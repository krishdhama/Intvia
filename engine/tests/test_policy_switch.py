"""Every SWITCH: next topic, agenda extension, stretch revisit, WRAP (TDD §3.6-3.7, C1)."""

from policy_helpers import AGENDA, decide, make_ctx, sig

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.events import ControlEvent
from intvia.logic import policy as policy_mod
from intvia.logic.policy import AnswerOutcome
from intvia.schemas import TopicState

STRONG = AnswerOutcome(intent="answer", signals=sig(P=0.8))


def _states(**statuses: str) -> dict[str, TopicState]:
    states = {t.name: TopicState(rung=t.entry_rung) for t in AGENDA}
    for name, status in statuses.items():
        states[name].status = status  # type: ignore[assignment]
    states["caching"] = TopicState(rung=3, status="active", turns=2, scored=2, score_ema=0.8)
    return states


def test_switch_enters_topic_fresh(policy: PolicyConfig, levels: LevelsConfig) -> None:
    states = _states()
    states["hashing"] = TopicState(rung=4, scaffolds=1, laterals=2)  # stale counters
    d = decide(make_ctx(states=states), STRONG, policy, levels)
    entered = d.topic_states["hashing"]
    assert (d.topic, d.revisit, d.budget_s) == ("hashing", False, None)
    assert (entered.rung, entered.scaffolds, entered.laterals, entered.status) == (
        1,
        0,
        0,
        "active",
    )


def test_switch_requests_agenda_extension(policy: PolicyConfig, levels: LevelsConfig) -> None:
    states = _states(hashing="solid", project_x="mastered")  # 2 pending left
    d = decide(make_ctx(states=states, remaining=900), STRONG, policy, levels)
    assert (d.move, d.extend, d.topic, d.rule) == ("SWITCH", True, None, "9")
    assert d.topic_states["caching"].status == "mastered"  # old topic already closed


def test_switch_topic_after_extension_never_extends_again(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    states = _states(hashing="solid", project_x="mastered")
    states["caching"].status = "mastered"
    ctx = make_ctx(states=states, remaining=900, extensions=1)
    d = policy_mod.switch_topic(ctx, policy, levels.levels["sde1"])
    assert (d.rule, d.move, d.extend, d.topic, d.kind) == (
        "extended",
        "SWITCH",
        False,
        "testing",
        "bridge",
    )


def test_switch_falls_back_to_stretch_revisit(policy: PolicyConfig, levels: LevelsConfig) -> None:
    states = _states(hashing="mastered", project_x="solid", testing="solid", git="struggling")
    skip = ControlEvent(action="skip")  # caching leaves as solid, so it is not a revisit candidate
    d = decide(make_ctx(states=states, extensions=2), skip, policy, levels)
    revisited = d.topic_states["hashing"]
    assert (d.move, d.topic, d.revisit) == ("SWITCH", "hashing", True)
    assert (revisited.rung, revisited.revisited, revisited.status) == (3, True, "active")


def test_switch_wraps_when_nothing_is_left(policy: PolicyConfig, levels: LevelsConfig) -> None:
    states = _states(hashing="solid", project_x="solid", testing="solid", git="struggling")
    d = decide(make_ctx(states=states, extensions=2), ControlEvent(action="skip"), policy, levels)
    assert (d.rule, d.move, d.kind, d.topic) == ("0", "WRAP", "closing", None)
    assert d.topic_states["caching"].status == "solid"


def test_just_mastered_topic_is_not_its_own_revisit(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    # D-005 (proposed): the topic being left is skipped, so nothing else mastered -> WRAP.
    states = _states(hashing="solid", project_x="solid", testing="solid", git="struggling")
    d = decide(make_ctx(states=states, extensions=2), STRONG, policy, levels)
    assert (d.move, d.topic) == ("WRAP", None)
    assert d.topic_states["caching"].status == "mastered"


def test_just_mastered_topic_revisits_a_different_mastered_topic(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    states = _states(hashing="solid", project_x="mastered", testing="solid", git="struggling")
    d = decide(make_ctx(states=states, extensions=2), STRONG, policy, levels)
    assert (d.move, d.topic, d.revisit) == ("SWITCH", "project_x", True)


def test_switch_passes_trimmed_budget(policy: PolicyConfig, levels: LevelsConfig) -> None:
    # 200 s left -> 80 s available: no topic fits, extension needs 480 s.
    d = decide(make_ctx(remaining=200), ControlEvent(action="skip"), policy, levels)
    assert (d.topic, d.budget_s) == ("hashing", 80)


def test_skip_with_no_time_left_wraps(policy: PolicyConfig, levels: LevelsConfig) -> None:
    # Row 0 (skip) runs before rule 1, so next_topic sees <= 0 s available (A-6).
    d = decide(make_ctx(remaining=100), ControlEvent(action="skip"), policy, levels)
    assert (d.move, d.skipped) == ("WRAP", True)
