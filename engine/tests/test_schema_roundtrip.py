"""Every public model survives model -> JSON -> model unchanged."""

import base64
import inspect

import pytest
from pydantic import BaseModel

from intvia import events, records, schemas
from intvia.events import (
    AnswerEvent,
    ControlEvent,
    SilenceEvent,
    SilencePlan,
    SpeechSegment,
    SpeechTimeline,
    SttMeta,
    Turn,
    TurnRecord,
)
from intvia.records import (
    AgendaDraft,
    ConfPoint,
    DimensionScore,
    Exchange,
    QuestionRow,
    QuotedPoint,
    Report,
    ReportHeader,
    ReportNarrative,
    SkillCoverage,
    StudyItem,
    TopicMapRow,
    TranscriptLine,
    WrittenTurn,
)
from intvia.schemas import (
    AnswerAnalysis,
    BodyLanguage,
    BodyMetrics,
    CandidateProfile,
    DomainCheck,
    Evidence,
    FitAnalysis,
    JobProfile,
    ParsedInputs,
    Project,
    Ratings,
    Role,
    Signals,
    SkillFit,
    Topic,
    TopicState,
)

MP3 = b"\xff\xfb\x90\x00" * 4  # not valid UTF-8
PLAN = SilencePlan(think_time_s=12, nudge1_text="n1", nudge2_text="n2", move_on_text="mo")
TIMELINE = SpeechTimeline(
    question_end_ts=1.0, first_speech_ts=3.5, segments=[SpeechSegment(start_ts=3.5, end_ts=9)]
)
RATINGS = Ratings(correctness=4, depth=3, problem_solving=4, ownership=None)
ANALYSIS = AnswerAnalysis(
    intent="answer",
    ratings=RATINGS,
    evidence={"depth": Evidence(justification="j", quote="q")},
    key_points_covered=[0],
    assertiveness=4,
    specificity=2,
)
SIGNALS = Signals(K=0.5, A=0.75, F=0.6, L=0.6, S=0.25, C=0.55, P=0.52)
BODY = BodyMetrics(
    frames=10,
    face_frames=9,
    eye_contact_frames=8,
    look_away_events=1,
    head_motion_mean=0.01,
    posture_shifts=0,
    expr={"neutral": 9, "tense": 1},
    answer_s=30,
)
BODY_LANGUAGE = BodyLanguage(
    face_in_frame_pct=90,
    eye_contact_pct=80,
    look_away_events=1,
    head_movement="moderate",
    posture="stable",
    expression_mix={"neutral": 0.9},
    tips=["t"],
    disclaimer="d",
)
RECORD = TurnRecord(
    text="Why?",
    kind="follow_up",
    silence_plan=PLAN,
    remaining_s=900,
    audio_ref="a1",
    move="DEEPEN",
    topic="caching",
    hook="redis in front",
    key_points=["x", "y", "z"],
    difficulty=3,
    rung=2,
)
CANDIDATE = CandidateProfile(
    name=None,
    skills=["python"],
    projects=[Project(name="p", tech=["redis"])],
    roles=[Role(title="intern", years=0.5)],
)
JOB = JobProfile(title="Backend Engineer", required_skills=["caching"])
DOMAIN = DomainCheck(jd_is_software_role=True, resume_is_software=False, reason="r")
TOPIC = Topic(name="caching", source="both", priority=1, entry_rung=2, budget_s=300)
QUOTE = QuotedPoint(point="p", quote="q")
STUDY = StudyItem(topic="t", what_to_practice="w", priority=1)
HEADER = ReportHeader(
    role="r",
    level="sde1",
    date="2026-11-28",
    duration_s=1700,
    overall_score=70,
    label="Almost there",
)
TOPIC_ROW = TopicMapRow(topic="t", deepest_rung=2, knowledge=0.5, confidence=None, outcome="solid")
QUESTION = QuestionRow(question="q", move=None, answer_summary="s", rating=3.5, missing_points=[])
LINE = TranscriptLine(t=1, speaker="candidate", text="hi", event=None)
DIM = DimensionScore(name="depth", score_1_5=3.2, weight=0.25)

INSTANCES: list[BaseModel] = [
    SpeechSegment(start_ts=0, end_ts=1),
    TIMELINE,
    SttMeta(source="whisper", audio_s=12.5),
    AnswerEvent(audio=MP3, timeline=TIMELINE, body_metrics=BODY, stt_meta=SttMeta(source="text")),
    SilenceEvent(phase="pre_answer", seconds=12, rung=1),
    ControlEvent(action="skip"),
    PLAN,
    Turn(text="t", audio_mp3=MP3, kind="question", silence_plan=PLAN, remaining_s=1, done=False),
    RECORD,
    RATINGS,
    Evidence(justification="j", quote="q"),
    ANALYSIS,
    SIGNALS,
    TOPIC,
    TopicState(rung=2, revisited=True),
    BODY,
    BODY_LANGUAGE,
    Project(name="p"),
    Role(title="r"),
    CANDIDATE,
    JOB,
    DOMAIN,
    ParsedInputs(candidate=CANDIDATE, job=JOB, domain_check=DOMAIN),
    SkillFit(skill="caching", status="strong", evidence="e"),
    FitAnalysis(skills=[SkillFit(skill="git", status="missing")]),
    Exchange(turn=RECORD, analysis=ANALYSIS, signals=SIGNALS, events=[{"type": "silence"}]),
    WrittenTurn(
        text="t", rephrase="r", key_points=["a", "b", "c"], concept="c", rung=2, difficulty=3
    ),
    AgendaDraft(topics=[TOPIC]),
    HEADER,
    DIM,
    TOPIC_ROW,
    ConfPoint(t=1, C=0.5, nudges=1),
    SkillCoverage(skill="s", status="partial"),
    QUESTION,
    QUOTE,
    STUDY,
    LINE,
    Report(
        header=HEADER,
        dimensions=[DIM],
        topic_map=[TOPIC_ROW],
        confidence_series=[ConfPoint(t=1, C=0.5, nudges=0)],
        skill_coverage=[SkillCoverage(skill="s", status="demonstrated")],
        questions=[QUESTION],
        strengths=[QUOTE] * 3,
        improvements=[QUOTE] * 3,
        study_plan=[STUDY] * 5,
        body_language=BODY_LANGUAGE,
        body_language_omitted_reason=None,
        transcript=[LINE],
    ),
    ReportNarrative(
        dimension_justifications={"depth": "j"},
        strengths=[QUOTE] * 3,
        improvements=[QUOTE] * 3,
        study_plan=[STUDY] * 5,
    ),
]


@pytest.mark.parametrize("model", INSTANCES, ids=lambda m: type(m).__name__)
def test_round_trip(model: BaseModel) -> None:
    assert type(model).model_validate_json(model.model_dump_json()) == model


def test_every_public_model_is_covered() -> None:
    covered = {type(m) for m in INSTANCES}
    public = {
        obj
        for mod in (events, schemas, records)
        for _, obj in inspect.getmembers(mod, inspect.isclass)
        if issubclass(obj, BaseModel) and obj is not BaseModel and obj.__module__ == mod.__name__
    }
    assert public - covered == set()


def test_turn_audio_is_base64_in_json() -> None:
    # Pydantic writes URL-safe base64; the HTTP API encodes audio_mp3_b64 itself (TDD §5).
    encoded = base64.urlsafe_b64encode(MP3).decode()
    assert f'"audio_mp3":"{encoded}"' in INSTANCES[7].model_dump_json()


def test_public_turn_hides_internal_fields() -> None:
    turn = RECORD.public(MP3)
    assert (turn.text, turn.audio_mp3, turn.kind, turn.remaining_s) == (
        "Why?",
        MP3,
        "follow_up",
        900,
    )
    dumped = turn.model_dump()
    assert not {"key_points", "hook", "rephrase", "audio_ref"} & dumped.keys()
