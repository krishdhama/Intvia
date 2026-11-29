"""logic/agenda.py: build_agenda checks, budget fitting, extension filtering (TDD §3.7, C1)."""

import pytest

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.logic import agenda
from intvia.schemas import Topic


def _t(
    name: str,
    src: str = "jd",
    prio: int = 1,
    rung: int = 1,
    budget: int = 200,
    anchor: str | None = None,
) -> Topic:
    return Topic.model_validate(
        {
            "name": name,
            "source": src,
            "priority": prio,
            "entry_rung": rung,
            "budget_s": budget,
            "anchor_key": anchor,
        }
    )


GOOD = [
    _t("a", "both", 1, 2),
    _t("b", "both", 2, 1),
    _t("c", "jd", 3),
    _t("d", "jd", 4),
    _t("e", "resume", 5, 2),
    _t("f", "resume", 6),
]


def test_valid_agenda_has_no_errors(levels: LevelsConfig) -> None:
    assert agenda.agenda_errors(GOOD, ["caching"], levels.levels["sde1"]) == []


@pytest.mark.parametrize(
    ("topics", "fragment"),
    [
        (GOOD[:5], "needs 6-10 topics, got 5"),
        ([*GOOD[:5], _t("a", "resume", 6)], "names must be unique"),
        ([*GOOD[:5], _t("z", "resume", 6, anchor="nope")], "anchor_key must be one of"),
        ([*GOOD[:5], _t("z", "resume", 6, rung=4)], "entry_rung must be at most 3"),
        ([*GOOD[:5], _t("z", "jd", 6, rung=2)], "JD-only topics start at entry_rung 1"),
        ([_t("x", "resume", 0), *GOOD[1:]], "priority order"),
        ([*GOOD[:5], _t("z", "resume", 5)], "priorities must be unique"),
    ],
)
def test_agenda_errors(levels: LevelsConfig, topics: list[Topic], fragment: str) -> None:
    errors = agenda.agenda_errors(topics, ["caching"], levels.levels["sde1"])
    assert any(fragment in e for e in errors), errors


def test_scale_is_exact() -> None:
    assert agenda.scale([1, 1, 1], 100) == [34, 33, 33]
    assert agenda.scale([0, 300], 90) == [1, 89]  # zero weights count as 1


def test_fit_budgets_matches_split(policy: PolicyConfig, levels: LevelsConfig) -> None:
    fitted = agenda.fit_budgets(GOOD, levels.levels["sde2"], policy)  # 60 / 40 of 1500
    resume = sum(t.budget_s for t in fitted if t.source != "jd")
    assert (resume, sum(t.budget_s for t in fitted) - resume) == (900, 600)


def test_extension_topics_filter_and_fit(policy: PolicyConfig, levels: LevelsConfig) -> None:
    drafts = [
        _t("Caching", budget=400, anchor="caching"),  # duplicate of an existing topic
        _t("kafka", budget=400, anchor="made_up"),
        _t("kafka", budget=400),  # duplicate inside the drafts
        _t("docker", "resume", budget=400, rung=1),
        _t("git", budget=400, anchor="git"),
        _t("extra", budget=400),  # over extension_topics (3)
    ]
    out = agenda.extension_topics(
        drafts, ["caching", "b"], ["git", "caching"], levels.levels["sde2"], 600, policy
    )
    assert [(t.name, t.anchor_key, t.entry_rung, t.priority) for t in out] == [
        ("kafka", None, 2, 3), ("docker", None, 2, 4), ("git", "git", 2, 5),
    ]  # fmt: skip
    assert sum(t.budget_s for t in out) == 600  # shrunk to the time left
    roomy = agenda.extension_topics(drafts[1:2], [], [], levels.levels["sde1"], 5000, policy)
    assert roomy[0].budget_s == 400


def test_extension_topics_nothing_valid(policy: PolicyConfig, levels: LevelsConfig) -> None:
    lvl = levels.levels["sde1"]
    assert agenda.extension_topics([_t("a")], ["A"], [], lvl, 600, policy) == []
    assert agenda.extension_topics([_t("new")], [], [], lvl, 0, policy) == []
