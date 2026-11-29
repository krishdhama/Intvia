"""Report sections computed in code (TDD §3.12, FR-37/FR-38). The LLM writes only words."""

from statistics import fmean

from intvia.config.models import LevelName, LevelProfile, PolicyConfig
from intvia.events import TurnKind
from intvia.logic import body, scoring
from intvia.logic.scoring import RatedAnswer
from intvia.records import (
    ConfPoint,
    Coverage,
    DimensionScore,
    Exchange,
    Outcome,
    QuestionRow,
    Report,
    ReportHeader,
    ReportNarrative,
    SkillCoverage,
    TopicMapRow,
    TranscriptLine,
)
from intvia.schemas import Topic, TopicState

NARRATIVE_UNAVAILABLE = "Narrative unavailable"
QUESTION_KINDS: frozenset[TurnKind] = frozenset({"question", "follow_up", "bridge"})
DEMONSTRATED_K = 0.6  # [ASSUMPTION] TDD §3.12 skill coverage
PARTIAL_K = 0.4


def counted(ex: Exchange) -> bool:
    """Scored exchanges plus no-answers enter the numbers; skipped ones never do."""
    return (ex.scored or ex.no_answer) and not ex.skipped and ex.signals is not None


def _on(history: list[Exchange], topic: str) -> list[Exchange]:
    return [ex for ex in history if ex.turn.topic == topic and counted(ex)]


def outcome(state: TopicState, cfg: PolicyConfig) -> Outcome:
    """Topic status as a report outcome; a topic still active is closed by the EMA rule."""
    if state.status in ("mastered", "solid", "struggling", "not_reached"):
        return state.status
    if state.status == "pending":
        return "not_reached"
    ema = state.score_ema
    return "solid" if ema is not None and ema >= cfg.policy.leave_solid_at_ema else "struggling"


def topic_map(
    agenda: list[Topic],
    states: dict[str, TopicState],
    history: list[Exchange],
    cfg: PolicyConfig,
) -> list[TopicMapRow]:
    rows = []
    for t in agenda:
        exs = _on(history, t.name)
        sigs = [ex.signals for ex in exs if ex.signals is not None]
        rows.append(
            TopicMapRow(
                topic=t.name,
                deepest_rung=max((ex.turn.rung for ex in exs), default=0),
                knowledge=fmean(s.K for s in sigs) if sigs else None,
                confidence=fmean(s.C for s in sigs) if sigs else None,
                outcome=outcome(states[t.name], cfg),
            )
        )
    return rows


def confidence_series(history: list[Exchange]) -> list[ConfPoint]:
    return [
        ConfPoint(
            t=ex.t_answer_end if ex.t_answer_end is not None else ex.t_question,
            C=ex.signals.C,
            nudges=ex.nudges,
        )
        for ex in history
        if counted(ex) and ex.signals is not None
    ]


def skill_coverage(
    required: list[str],
    agenda: list[Topic],
    rows: list[TopicMapRow],
    history: list[Exchange],
) -> list[SkillCoverage]:
    """demonstrated: a covering topic ended mastered/solid with mean K >= 0.6; partial: any
    answer on a covering topic had K >= 0.4; else not_shown."""
    by_topic = {r.topic: r for r in rows}
    out = []
    for skill in required:
        key = skill.lower()
        topics = [t.name for t in agenda if key in (s.lower() for s in t.jd_skills)]
        status: Coverage = "not_shown"
        if any(
            by_topic[n].outcome in ("mastered", "solid")
            and (by_topic[n].knowledge or 0) >= DEMONSTRATED_K
            for n in topics
        ):
            status = "demonstrated"
        elif any(
            ex.signals.K >= PARTIAL_K
            for n in topics
            for ex in _on(history, n)
            if ex.signals is not None
        ):
            status = "partial"
        out.append(SkillCoverage(skill=skill, status=status))
    return out


def rated(ex: Exchange, resume_topic: bool) -> RatedAnswer | None:
    """The exchange as scoring sees it: LLM ratings, or all 1s for a no-answer."""
    if not counted(ex) or ex.signals is None:
        return None
    if ex.no_answer or ex.analysis is None:
        ratings = scoring.no_answer_ratings(resume_topic)
    else:
        ratings = ex.analysis.ratings
        if not resume_topic:  # ownership applies to resume topics only
            ratings = ratings.model_copy(update={"ownership": None})
    return RatedAnswer(difficulty=ex.turn.difficulty, ratings=ratings, C=ex.signals.C)


def questions(history: list[Exchange], resume_topics: set[str]) -> list[QuestionRow]:
    rows = []
    for ex in history:
        if ex.turn.kind not in QUESTION_KINDS:
            continue
        ra = rated(ex, ex.turn.topic in resume_topics)
        covered: set[int] = set()
        if ex.analysis is not None and not ex.no_answer:
            covered = set(ex.analysis.key_points_covered)
        if ex.skipped:
            summary = "Skipped"
        elif ex.no_answer:
            summary = "No answer"
        else:
            summary = ex.analysis.answer_summary if ex.analysis else ""
        rows.append(
            QuestionRow(
                question=ex.turn.text,
                move=ex.move,
                answer_summary=summary,
                rating=None if ra is None else round(scoring.answer_rating(ra), 2),
                missing_points=[kp for i, kp in enumerate(ex.turn.key_points) if i not in covered],
                skipped=ex.skipped,
            )
        )
    return rows


def transcript(history: list[Exchange]) -> list[TranscriptLine]:
    lines = []
    for ex in history:
        lines.append(TranscriptLine(t=ex.t_question, speaker="interviewer", text=ex.turn.text))
        for e in ex.events:
            label = " ".join(str(e[k]) for k in ("type", "phase", "action", "rung") if k in e)
            lines.append(TranscriptLine(t=ex.t_question, speaker="candidate", text="", event=label))
        if ex.transcript:
            t = ex.t_answer_end if ex.t_answer_end is not None else ex.t_question
            lines.append(TranscriptLine(t=t, speaker="candidate", text=ex.transcript))
    return lines


def build(
    *,
    role: str,
    level_name: LevelName,
    level: LevelProfile,
    date: str,
    duration_s: int,
    agenda: list[Topic],
    states: dict[str, TopicState],
    history: list[Exchange],
    required_skills: list[str],
    narrative: ReportNarrative | None,
    ended_early: bool,
    cfg: PolicyConfig,
) -> Report:
    """Assemble the full report. Numbers never come from the narrative."""
    resume_topics = {t.name for t in agenda if t.source != "jd"}
    answers = [
        ra for ex in history if (ra := rated(ex, ex.turn.topic in resume_topics)) is not None
    ]
    summary = scoring.summarize(answers, level, cfg.scoring)
    just = narrative.dimension_justifications if narrative else {}
    dims = [
        DimensionScore(
            name=d,
            score_1_5=round(v, 2),
            weight=cfg.scoring.dimension_weights[d],
            justification=just.get(d, NARRATIVE_UNAVAILABLE),
        )
        for d, v in summary.dimensions.items()
    ]
    tmap = topic_map(agenda, states, history, cfg)
    result = body.aggregate([ex.body_metrics for ex in history if counted(ex)], cfg.scoring)
    return Report(
        header=ReportHeader(
            role=role,
            level=level_name,
            date=date,
            duration_s=duration_s,
            overall_score=summary.overall,
            label=summary.label,
            ended_early=ended_early,
        ),
        dimensions=dims,
        topic_map=tmap,
        confidence_series=confidence_series(history),
        skill_coverage=skill_coverage(required_skills, agenda, tmap, history),
        questions=questions(history, resume_topics),
        strengths=narrative.strengths if narrative else [],
        improvements=narrative.improvements if narrative else [],
        study_plan=narrative.study_plan if narrative else [],
        body_language=result.body_language,
        body_language_omitted_reason=result.omitted_reason,
        transcript=transcript(history),
    )


def with_narrative(rep: Report, narrative: ReportNarrative) -> Report:
    """Add the LLM's words to a numbers-only report; numbers are left untouched."""
    just = narrative.dimension_justifications
    dims = [
        d.model_copy(update={"justification": just.get(d.name, d.justification)})
        for d in rep.dimensions
    ]
    return rep.model_copy(
        update={
            "dimensions": dims,
            "strengths": narrative.strengths,
            "improvements": narrative.improvements,
            "study_plan": narrative.study_plan,
        }
    )
