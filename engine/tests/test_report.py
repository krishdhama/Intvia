"""Derived report sections and the full Report (TDD §3.12, build prompt §8)."""

from typing import Any

import pytest

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.events import TurnRecord
from intvia.logic import report
from intvia.logic.signals import no_answer
from intvia.records import Exchange, QuotedPoint, ReportNarrative, StudyItem
from intvia.schemas import (
    AnswerAnalysis,
    BodyMetrics,
    Ratings,
    Signals,
    Topic,
    TopicState,
    TopicStatus,
)


def _t(name: str, src: str, prio: int, rung: int, budget: int, *skills: str) -> Topic:
    return Topic(
        name=name,
        source=src,
        priority=prio,
        entry_rung=rung,
        budget_s=budget,
        jd_skills=list(skills),
    )


AGENDA = [
    _t("caching", "both", 1, 2, 400, "caching"),
    _t("hashing", "jd", 2, 1, 300, "Hashing"),
    _t("testing", "jd", 3, 1, 300, "Testing"),
    _t("git", "jd", 4, 1, 200, "Git"),
    _t("project_x", "resume", 5, 2, 300),
]  # fmt: skip
STATES = {
    "caching": TopicState(rung=3, status="mastered", score_ema=0.75),
    "hashing": TopicState(rung=1, status="struggling", score_ema=0.0),
    "testing": TopicState(rung=1, status="solid", score_ema=0.6),
    "git": TopicState(rung=1, status="struggling"),
    "project_x": TopicState(rung=2),
}
BODY = BodyMetrics(
    frames=100,
    face_frames=90,
    eye_contact_frames=80,
    look_away_events=0,
    head_motion_mean=0.001,
    posture_shifts=0,
    expr={"neutral": 100},
    answer_s=60,
)


def _sig(K: float, C: float) -> Signals:
    return Signals(K=K, A=0.5, F=0.5, L=0.5, S=0.5, C=C, P=0.6 * K + 0.4 * C)


def _an(c: int, d: int, ps: int, own: int | None, covered: list[int], **kw: Any) -> AnswerAnalysis:
    return AnswerAnalysis(
        intent=kw.get("intent", "answer"),
        ratings=Ratings(correctness=c, depth=d, problem_solving=ps, ownership=own),
        key_points_covered=covered,
        assertiveness=3,
        specificity=3,
        answer_summary=kw.get("summary", "summary"),
    )


def _ex(kind: str, topic: str | None, diff: int = 3, rung: int = 1, **kw: Any) -> Exchange:
    turn = TurnRecord(
        text=f"{kind} on {topic}",
        kind=kind,
        remaining_s=1000,
        topic=topic,
        key_points=["kp a", "kp b", "kp c"],
        difficulty=diff,
        rung=rung,
    )
    return Exchange(turn=turn, **kw)


HISTORY = [
    _ex("greeting", None, transcript="I studied CS.", t_question=0, t_answer_end=60),
    _ex(
        "question", "caching", rung=2, move="SWITCH", transcript="TTL and invalidation.",
        analysis=_an(4, 3, 4, 5, [0, 1], summary="Explained TTL"), signals=_sig(0.7, 0.6),
        scored=True, t_question=200, t_answer_end=260, body_metrics=BODY,
    ),
    _ex(
        "follow_up", "caching", rung=3, move="DEEPEN", transcript="Stampede locks.",
        analysis=_an(5, 5, 4, 4, [0, 1, 2]), signals=_sig(0.9, 0.8),
        scored=True, t_question=270, t_answer_end=330,
    ),
    _ex(
        "bridge", "hashing", move="SWITCH", no_answer=True, signals=no_answer(), nudges=2,
        t_question=400, events=[{"type": "silence", "phase": "pre_answer", "rung": 1}],
    ),
    _ex(
        "bridge", "testing", diff=4, move="SWITCH", transcript="Mocks.",
        analysis=_an(3, 3, 3, 2, [0]), signals=_sig(0.5, 0.5),
        scored=True, t_question=500, t_answer_end=560,
    ),
    _ex(
        "follow_up", "testing", move="PROBE", transcript="What do you mean?",
        analysis=_an(3, 3, 3, None, [], intent="clarification_request", summary="Asked"),
        t_question=570, t_answer_end=575,
    ),
    _ex("bridge", "git", move="SWITCH", skipped=True, t_question=600,
        events=[{"type": "control", "action": "skip"}]),
    _ex("closing", None, move="WRAP", t_question=1700),
]  # fmt: skip


@pytest.mark.parametrize(
    ("status", "ema", "expected"),
    [
        ("mastered", None, "mastered"),
        ("solid", None, "solid"),
        ("struggling", None, "struggling"),
        ("not_reached", None, "not_reached"),
        ("pending", 0.9, "not_reached"),
        ("active", 0.6, "solid"),
        ("active", 0.59, "struggling"),
        ("active", None, "struggling"),
    ],
)
def test_outcome(
    policy: PolicyConfig, status: TopicStatus, ema: float | None, expected: str
) -> None:
    assert report.outcome(TopicState(rung=1, status=status, score_ema=ema), policy) == expected


def test_topic_map(policy: PolicyConfig) -> None:
    rows = {r.topic: r for r in report.topic_map(AGENDA, STATES, HISTORY, policy)}
    assert (rows["caching"].deepest_rung, rows["caching"].outcome) == (3, "mastered")
    assert rows["caching"].knowledge == pytest.approx(0.8)  # (0.7 + 0.9) / 2
    assert rows["caching"].confidence == pytest.approx(0.7)
    assert (rows["hashing"].knowledge, rows["hashing"].outcome) == (0, "struggling")  # no-answer
    assert rows["testing"].knowledge == pytest.approx(0.5)  # clarification not counted
    assert (rows["git"].deepest_rung, rows["git"].knowledge) == (0, None)  # skipped only
    assert rows["project_x"].outcome == "not_reached"


def test_confidence_series() -> None:
    points = [(p.t, p.C, p.nudges) for p in report.confidence_series(HISTORY)]
    # The no-answer has no answer end, so it is placed at its question time.
    assert points == [(260, 0.6, 0), (330, 0.8, 0), (400, 0, 2), (560, 0.5, 0)]


def test_skill_coverage(policy: PolicyConfig) -> None:
    rows = report.topic_map(AGENDA, STATES, HISTORY, policy)
    cov = report.skill_coverage(["Caching", "Hashing", "Testing", "Docker"], AGENDA, rows, HISTORY)
    assert [c.status for c in cov] == ["demonstrated", "not_shown", "partial", "not_shown"]


def test_rated_drops_ownership_on_jd_topics() -> None:
    ra = report.rated(HISTORY[4], resume_topic=False)
    assert ra is not None and ra.ratings.ownership is None
    assert report.rated(HISTORY[5], resume_topic=False) is None  # clarification
    na = report.rated(HISTORY[3], resume_topic=True)
    assert na is not None and na.ratings.ownership == 1


def test_questions() -> None:
    rows = report.questions(HISTORY, {"caching", "project_x"})
    assert [r.answer_summary for r in rows] == [
        "Explained TTL", "summary", "No answer", "summary", "Asked", "Skipped",
    ]  # fmt: skip
    assert [r.missing_points for r in rows[:3]] == [["kp c"], [], ["kp a", "kp b", "kp c"]]
    # Ratings: mean of applicable dims, communication = 1 + 4C.
    # caching #1: (4 + 3 + 4 + 3.4 + 5) / 5 = 3.88; no-answer: (1 + 1 + 1 + 1) / 4 = 1.
    assert [r.rating for r in rows] == [3.88, 4.44, 1.0, 3.0, None, None]
    assert rows[5].skipped and rows[2].move == "SWITCH"


def test_question_without_analysis_has_empty_summary() -> None:
    ex = _ex("question", "caching", signals=_sig(0.5, 0.5), scored=True)
    row = report.questions([ex], {"caching"})[0]
    assert (row.answer_summary, row.missing_points) == ("", ["kp a", "kp b", "kp c"])


def test_transcript() -> None:
    lines = report.transcript(HISTORY[:4])
    assert [(ln.speaker, ln.text, ln.event) for ln in lines] == [
        ("interviewer", "greeting on None", None),
        ("candidate", "I studied CS.", None),
        ("interviewer", "question on caching", None),
        ("candidate", "TTL and invalidation.", None),
        ("interviewer", "follow_up on caching", None),
        ("candidate", "Stampede locks.", None),
        ("interviewer", "bridge on hashing", None),
        ("candidate", "", "silence pre_answer 1"),
    ]
    assert lines[1].t == 60


NARRATIVE = ReportNarrative(
    dimension_justifications={"correctness": "Accurate on caching."},
    strengths=[QuotedPoint(point=f"s{i}", quote="TTL") for i in range(3)],
    improvements=[QuotedPoint(point=f"i{i}") for i in range(3)],
    study_plan=[StudyItem(topic=f"t{i}", what_to_practice="x", priority=i + 1) for i in range(5)],
)


def _build(policy: PolicyConfig, levels: LevelsConfig, narrative: ReportNarrative | None) -> Any:
    return report.build(
        role="Backend Engineer",
        level_name="sde1",
        level=levels.levels["sde1"],
        date="2026-11-28",
        duration_s=1750,
        agenda=AGENDA,
        states=STATES,
        history=HISTORY,
        required_skills=["Caching"],
        narrative=narrative,
        ended_early=False,
        cfg=policy,
    )


def test_build_full_report(policy: PolicyConfig, levels: LevelsConfig) -> None:
    rep = _build(policy, levels, NARRATIVE)
    # w = difficulty / 3: both caching answers and the no-answer w = 1, testing w = 4/3.
    # Σw = 13/3 over correctness, depth, problem solving and communication.
    #   correctness = (4 + 5 + 1 + 4/3·3) / (13/3) = 14 / 4.3333 = 3.2308
    #   depth       = (3 + 5 + 1 + 4)     / 4.3333 = 3.0
    #   problem     = (4 + 4 + 1 + 4)     / 4.3333 = 3.0
    #   comm (1+4C) = (3.4 + 4.2 + 1 + 4/3·3) / 4.3333 = 12.6 / 4.3333 = 2.9077
    #   ownership: caching only (resume topic) = (5 + 4) / 2 = 4.5
    # overall = 100·(0.30·0.5577 + 0.25·0.5 + 0.15·0.5 + 0.15·0.4769 + 0.15·0.875)
    #         = 100·(0.16731 + 0.125 + 0.075 + 0.07154 + 0.13125) = 57.01 → 57
    dims = {d.name: d.score_1_5 for d in rep.dimensions}
    assert dims == {
        "correctness": 3.23,
        "depth": 3.0,
        "problem_solving": 3.0,
        "communication": 2.91,
        "ownership": 4.5,
    }
    assert (rep.header.overall_score, rep.header.label) == (57, "Needs practice")
    assert rep.dimensions[0].justification == "Accurate on caching."
    assert rep.dimensions[1].justification == report.NARRATIVE_UNAVAILABLE
    assert len(rep.strengths) == 3 and len(rep.study_plan) == 5
    assert rep.body_language is not None and rep.body_language_omitted_reason is None
    assert [c.status for c in rep.skill_coverage] == ["demonstrated"]


def test_build_without_narrative(policy: PolicyConfig, levels: LevelsConfig) -> None:
    rep = _build(policy, levels, None)
    assert rep.strengths == rep.improvements == rep.study_plan == []
    assert {d.justification for d in rep.dimensions} == {report.NARRATIVE_UNAVAILABLE}
    assert rep.header.overall_score == 57  # numbers never depend on the narrative
