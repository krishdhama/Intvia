"""Event contract (TDD §3.1). Turn/TurnRecord arrive with the engine in P3."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from intvia.schemas import BodyMetrics

Level = Literal["intern", "sde1", "sde2"]
TurnKind = Literal["greeting", "question", "follow_up", "nudge", "backchannel", "bridge", "closing"]
Move = Literal[
    "WRAP",
    "CLARIFY_BACK",
    "SCAFFOLD",
    "SWITCH",
    "CHALLENGE",
    "DEEPEN",
    "PROBE",
    "LATERAL",
    "NUDGE",
    "REPEAT",
]


class SpeechSegment(BaseModel):
    start_ts: float  # seconds, client monotonic clock
    end_ts: float


class SpeechTimeline(BaseModel):
    question_end_ts: float  # when interviewer audio finished (or barge-in time)
    first_speech_ts: float | None  # None = never spoke
    segments: list[SpeechSegment] = []
    pauses: list[float] = []  # durations (s) of gaps between segments


class SttMeta(BaseModel):
    source: Literal["whisper", "browser", "text"]
    audio_s: float = 0
    stt_fallback: bool = False


class AnswerEvent(BaseModel):
    type: Literal["answer"] = "answer"
    audio: bytes | None = None
    text: str | None = None
    fallback_text: str | None = None
    timeline: SpeechTimeline | None = None
    body_metrics: BodyMetrics | None = None  # report only, never routing (FR-34)
    stt_meta: SttMeta | None = None

    @model_validator(mode="after")
    def _has_content(self) -> Self:
        if self.audio is None and self.text is None:
            raise ValueError("answer needs audio or text")
        return self


class SilenceEvent(BaseModel):
    type: Literal["silence"] = "silence"
    phase: Literal["pre_answer", "mid_answer"]
    seconds: float = Field(ge=0)
    rung: Literal[1, 2, 3]


class ControlEvent(BaseModel):
    type: Literal["control"] = "control"
    action: Literal["repeat", "skip", "end"]


Event = Annotated[AnswerEvent | SilenceEvent | ControlEvent, Field(discriminator="type")]


class SilencePlan(BaseModel):
    think_time_s: float  # 6 + 2·difficulty, max 16
    nudge1_text: str
    nudge2_text: str  # the turn's rephrase
    move_on_text: str
    nudge_gap_s: float = 12
    midanswer_backchannel_s: float = 5
    end_of_turn_pause_s: float = 2.5
    eot_check_s: float = 1.5
    max_answer_s: float = 180
