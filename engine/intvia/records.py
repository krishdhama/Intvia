"""History, LLM-written turns and the report (TDD §3.3, §3.10, build prompt §8).

Kept apart from schemas.py because these need events.py, which itself imports schemas.py.
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from intvia.config.models import LevelName
from intvia.events import Move, TurnRecord
from intvia.schemas import AnswerAnalysis, BodyLanguage, BodyMetrics, Signals, Topic


class Exchange(BaseModel):
    """One interviewer turn and what came back while it was open."""

    turn: TurnRecord
    transcript: str | None = None
    analysis: AnswerAnalysis | None = None
    signals: Signals | None = None
    move: Move | None = None  # move that produced `turn`
    events: list[dict[str, Any]] = []  # silence/control events received while this turn was open
    nudges: int = 0
    no_answer: bool = False
    skipped: bool = False
    t_question: float = 0  # seconds since started_at
    t_answer_end: float | None = None
    body_metrics: BodyMetrics | None = None  # report only (FR-34)
    scored: bool = False  # False for warm-up, clarification, meta_request


class WrittenTurn(BaseModel):
    """write_turn LLM output (TDD §3.10)."""

    text: str
    rephrase: str
    key_points: list[str] = Field(min_length=3, max_length=5)
    concept: str
    rung: int = Field(ge=1, le=4)
    difficulty: int = Field(ge=1, le=5)
    hook: str | None = None  # required for same-topic moves (C6)


class AgendaDraft(BaseModel):
    """build_agenda / extend_agenda LLM output."""

    topics: list[Topic]


# --- Report (build prompt §8) ---------------------------------------------------------

Outcome = Literal["mastered", "solid", "struggling", "not_reached"]
Coverage = Literal["demonstrated", "partial", "not_shown"]
Label = Literal["Ready", "Almost there", "Needs practice"]


class ReportHeader(BaseModel):
    role: str
    level: LevelName
    date: str  # ISO date of the interview (UTC)
    duration_s: int
    overall_score: int = Field(ge=0, le=100)
    label: Label
    ended_early: bool = False  # C9: "Interview ended early"


class DimensionScore(BaseModel):
    name: str
    score_1_5: float = Field(ge=1, le=5)
    weight: float
    justification: str = ""


class TopicMapRow(BaseModel):
    topic: str
    deepest_rung: int
    knowledge: float | None  # mean K; None when never scored
    confidence: float | None  # mean C
    outcome: Outcome


class ConfPoint(BaseModel):
    t: float
    C: float
    nudges: int


class SkillCoverage(BaseModel):
    skill: str
    status: Coverage


class QuestionRow(BaseModel):
    question: str
    move: Move | None
    answer_summary: str
    rating: float | None  # None when skipped or not scored
    missing_points: list[str]
    skipped: bool = False


class QuotedPoint(BaseModel):
    point: str
    quote: str = ""


class StudyItem(BaseModel):
    topic: str
    what_to_practice: str
    priority: int = Field(ge=1)


class TranscriptLine(BaseModel):
    t: float
    speaker: Literal["interviewer", "candidate"]
    text: str
    event: str | None = None  # e.g. "silence pre_answer rung 1", "control skip"


class Report(BaseModel):
    header: ReportHeader
    dimensions: list[DimensionScore]
    topic_map: list[TopicMapRow]
    confidence_series: list[ConfPoint]
    skill_coverage: list[SkillCoverage]
    questions: list[QuestionRow]
    strengths: list[QuotedPoint]
    improvements: list[QuotedPoint]
    study_plan: list[StudyItem]
    body_language: BodyLanguage | None
    body_language_omitted_reason: str | None
    transcript: list[TranscriptLine]


class ReportNarrative(BaseModel):
    """generate_report LLM output: words only, never numbers."""

    dimension_justifications: dict[str, str]
    strengths: Annotated[list[QuotedPoint], Field(min_length=3, max_length=3)]
    improvements: Annotated[list[QuotedPoint], Field(min_length=3, max_length=3)]
    study_plan: Annotated[list[StudyItem], Field(min_length=5, max_length=8)]
