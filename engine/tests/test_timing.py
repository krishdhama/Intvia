from datetime import UTC, datetime, timedelta

import pytest

from intvia.config.models import PolicyConfig
from intvia.logic import timing
from intvia.logic.timing import Section
from intvia.schemas import Source, Topic, TopicState, TopicStatus

T0 = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
SPLIT: dict[Section, float] = {"resume": 0.5, "concepts": 0.5}


def _topic(name: str, source: Source, priority: int, budget: int = 240) -> Topic:
    return Topic(name=name, source=source, priority=priority, entry_rung=1, budget_s=budget)


def _states(agenda: list[Topic], **status: TopicStatus) -> dict[str, TopicState]:
    return {t.name: TopicState(rung=1, status=status.get(t.name, "pending")) for t in agenda}


AGENDA = [
    _topic("caching", "both", 1),
    _topic("hashing", "jd", 2),
    _topic("project_x", "resume", 3),
    _topic("testing", "jd", 4),
]


@pytest.mark.parametrize(
    ("started", "seconds", "remaining"),
    [(None, 999, 1800), (T0, 0, 1800), (T0, 600.5, 1199), (T0, 1900, -100)],
)
def test_remaining(
    policy: PolicyConfig, started: datetime | None, seconds: float, remaining: int
) -> None:
    now = T0 + timedelta(seconds=seconds)
    assert timing.remaining_s(started, now, policy.interview) == remaining


@pytest.mark.parametrize(
    ("started", "seconds", "expected"),
    [
        (None, 5000, "warmup"),  # clock not started yet (C11)
        (T0, 0, "warmup"),
        (T0, 179, "warmup"),
        (T0, 180, "main"),
        (T0, 1679, "main"),
        (T0, 1680, "wrap"),  # 120 s left
        (T0, 1799, "wrap"),
        (T0, 1800, "overrun"),  # hard stop; a running answer may finish
        (T0, 1919, "overrun"),
        (T0, 1920, "over"),  # 32:00
    ],
)
def test_phase(policy: PolicyConfig, started: datetime | None, seconds: int, expected: str) -> None:
    assert timing.phase(started, T0 + timedelta(seconds=seconds), policy.interview) == expected


def _next(
    policy: PolicyConfig,
    states: dict[str, TopicState],
    remaining: int = 1500,
    extensions: int = 0,
    agenda: list[Topic] = AGENDA,
    allow_extend: bool = True,
) -> timing.NextTopic:
    return timing.next_topic(
        agenda, states, remaining, extensions, SPLIT, policy, allow_extend=allow_extend
    )


def test_picks_best_priority_when_sections_are_even(policy: PolicyConfig) -> None:
    result = _next(policy, _states(AGENDA))
    assert (result.action, result.topic, result.budget_s) == ("topic", "caching", None)


def test_prefers_section_with_larger_deficit(policy: PolicyConfig) -> None:
    states = _states(AGENDA, caching="solid")
    states["caching"].time_used_s = 300  # resume deficit 450, concepts deficit 750
    assert _next(policy, states).topic == "hashing"


def test_priority_tie_goes_to_agenda_order(policy: PolicyConfig) -> None:
    agenda = [_topic("b", "jd", 2), _topic("a", "jd", 2), *AGENDA[2:]]
    states = _states(agenda)
    states["project_x"].time_used_s = 100  # concepts section leads
    assert _next(policy, states, agenda=agenda).topic == "b"


def test_skips_topics_that_do_not_fit(policy: PolicyConfig) -> None:
    agenda = [_topic("big", "both", 1, budget=900), _topic("small", "resume", 2, budget=200)]
    # available 380: "big" (900) does not fit; too little time left to extend (< 480)
    assert _next(policy, _states(agenda), remaining=500, agenda=agenda).topic == "small"


def test_trims_budget_when_nothing_fits(policy: PolicyConfig) -> None:
    states = _states(AGENDA, caching="solid", hashing="solid")
    result = _next(policy, states, remaining=300, allow_extend=False)  # available = 180
    assert (result.action, result.topic, result.budget_s) == ("topic", "project_x", 180)


@pytest.mark.parametrize("remaining", [120, 60])
def test_wraps_when_no_time_left(policy: PolicyConfig, remaining: int) -> None:
    assert _next(policy, _states(AGENDA), remaining=remaining).action == "wrap"


# --- Agenda extension (v1.1, C1) -------------------------------------------------------


def test_extends_when_two_or_fewer_pending_with_time(policy: PolicyConfig) -> None:
    states = _states(AGENDA, caching="solid", hashing="mastered")
    assert _next(policy, states, remaining=600).action == "extend"  # available 480


@pytest.mark.parametrize(
    ("statuses", "remaining", "extensions", "allow"),
    [
        ({"caching": "solid"}, 1500, 0, True),  # 3 pending > 2
        ({"caching": "solid", "hashing": "solid"}, 599, 0, True),  # available 479 < 480
        ({"caching": "solid", "hashing": "solid"}, 1500, 2, True),  # max extensions used
        ({"caching": "solid", "hashing": "solid"}, 1500, 0, False),  # re-run after extend_agenda
    ],
)
def test_no_extension_unless_all_conditions_hold(
    policy: PolicyConfig,
    statuses: dict[str, TopicStatus],
    remaining: int,
    extensions: int,
    allow: bool,
) -> None:
    result = _next(policy, _states(AGENDA, **statuses), remaining, extensions, allow_extend=allow)
    assert result.action == "topic"


# --- Stretch revisit and WRAP ----------------------------------------------------------

DONE: dict[str, TopicStatus] = {
    "caching": "solid",
    "hashing": "mastered",
    "project_x": "mastered",
    "testing": "struggling",
}


def test_revisits_best_priority_mastered_topic(policy: PolicyConfig) -> None:
    result = _next(policy, _states(AGENDA, **DONE), extensions=2)
    assert (result.action, result.topic) == ("revisit", "hashing")


def test_revisit_skips_the_topic_being_left(policy: PolicyConfig) -> None:
    states = _states(AGENDA, **DONE)
    result = timing.next_topic(AGENDA, states, 1500, 2, SPLIT, policy, leaving="hashing")
    assert (result.action, result.topic) == ("revisit", "project_x")


def test_revisit_only_once_per_topic(policy: PolicyConfig) -> None:
    states = _states(AGENDA, **DONE)
    states["hashing"].revisited = True
    assert _next(policy, states, extensions=2).topic == "project_x"


def test_wraps_when_no_revisit_left(policy: PolicyConfig) -> None:
    states = _states(AGENDA, **DONE)
    states["hashing"].revisited = states["project_x"].revisited = True
    assert _next(policy, states, extensions=2).action == "wrap"


def test_wraps_when_revisit_disabled(policy: PolicyConfig) -> None:
    cfg = policy.model_copy(
        update={"agenda": policy.agenda.model_copy(update={"stretch_revisit": False})}
    )
    assert _next(cfg, _states(AGENDA, **DONE), extensions=2).action == "wrap"


def test_extension_comes_before_revisit(policy: PolicyConfig) -> None:
    assert _next(policy, _states(AGENDA, **DONE), extensions=1).action == "extend"
