"""Domain schemas (TDD §3.3, §6.3). Exchange and Report live in records.py (they need events)."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Source = Literal["resume", "jd", "both"]
TopicStatus = Literal["pending", "active", "mastered", "solid", "struggling", "not_reached"]
Intent = Literal["answer", "clarification_request", "dont_know", "off_topic", "meta_request"]

Rating = Annotated[int, Field(ge=1, le=5)]


class Project(BaseModel):
    name: str
    summary: str = ""
    own_role: str = ""
    tech: list[str] = []


class Role(BaseModel):
    title: str
    company: str = ""
    years: float = 0
    highlights: list[str] = []


class CandidateProfile(BaseModel):
    name: str | None = None
    skills: list[str] = []
    projects: list[Project] = []
    roles: list[Role] = []
    years: float = 0


class JobProfile(BaseModel):
    title: str
    required_skills: list[str] = []
    nice_to_have: list[str] = []
    seniority: str | None = None


class DomainCheck(BaseModel):
    """C12: a non-software JD fails setup; a non-software resume alone is a warning."""

    jd_is_software_role: bool
    resume_is_software: bool
    reason: str = ""


class ParsedInputs(BaseModel):
    """The parse_inputs LLM output."""

    candidate: CandidateProfile
    job: JobProfile
    domain_check: DomainCheck


class SkillFit(BaseModel):
    skill: str
    status: Literal["strong", "claimed", "missing"]
    evidence: str = ""


class FitAnalysis(BaseModel):
    skills: list[SkillFit] = []


class Ratings(BaseModel):
    """1-5 each; ownership is None when the topic is not from the resume."""

    correctness: Rating
    depth: Rating
    problem_solving: Rating
    ownership: Rating | None = None


class Evidence(BaseModel):
    justification: str
    quote: str


class AnswerAnalysis(BaseModel):
    intent: Intent
    ratings: Ratings
    evidence: dict[str, Evidence] = {}
    key_points_covered: list[int] = []  # indexes into last_turn.key_points
    assertiveness: Rating
    specificity: Rating
    new_claims: list[str] = []
    gaps: list[str] = []
    answer_summary: str = ""


class Signals(BaseModel):
    K: float
    A: float
    F: float
    L: float
    S: float
    C: float
    P: float


class Topic(BaseModel):
    name: str  # matches a levels.yaml anchors key when possible
    source: Source
    priority: int  # 1 = highest
    entry_rung: Literal[1, 2, 3, 4]
    budget_s: int
    anchor_key: str | None = None
    jd_skills: list[str] = []


class TopicState(BaseModel):
    rung: int
    turns: int = 0
    score_ema: float | None = None
    scaffolds: int = 0
    laterals: int = 0
    ceiling_challenged: bool = False
    status: TopicStatus = "pending"
    time_used_s: float = 0
    deepest_rung: int = 0
    scored: int = 0  # scored answers on this topic (rule 6 guard, C3)
    revisited: bool = False  # stretch revisit used (C1)


class BodyMetrics(BaseModel):
    """Per-answer payload from the browser (TDD §6.3): numbers only, never images."""

    frames: int = Field(ge=0)
    face_frames: int = Field(ge=0)
    eye_contact_frames: int = Field(ge=0)
    look_away_events: int = Field(ge=0)
    head_motion_mean: float = Field(ge=0)
    posture_shifts: int = Field(ge=0)
    expr: dict[Literal["neutral", "positive", "tense"], int]
    answer_s: float = Field(ge=0)


HeadMovement = Literal["low", "moderate", "high"]
Posture = Literal["stable", "some shifting", "frequent shifting"]


class BodyLanguage(BaseModel):
    face_in_frame_pct: float
    eye_contact_pct: float
    look_away_events: int
    head_movement: HeadMovement
    posture: Posture
    expression_mix: dict[str, float]
    tips: list[str]
    disclaimer: str
