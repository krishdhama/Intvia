"""Event contract and turns (TDD §3.1, v1.1 C5/C6)."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from intvia.schemas import BodyMetrics

# Audio bytes are not valid UTF-8, so JSON carries them as base64.
B64 = ConfigDict(ser_json_bytes="base64", val_json_bytes="base64")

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
    model_config = B64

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


class Turn(BaseModel):
    """Public: what clients receive. Never carries key points (FR-17)."""

    model_config = B64

    text: str
    audio_mp3: bytes | None  # None: the client speaks the text with browser TTS
    kind: TurnKind
    silence_plan: SilencePlan | None  # None for nudge/backchannel/closing: keep current timers
    remaining_s: int
    done: bool


class TurnRecord(BaseModel):
    """Internal: stored in graph state, never sent to clients. Holds audio refs, not bytes (C5)."""

    text: str
    kind: TurnKind
    silence_plan: SilencePlan | None = None
    remaining_s: int
    done: bool = False
    audio_ref: str | None = None  # key into turn_audio or a clip name; never bytes
    rephrase_audio_ref: str | None = None
    move: Move | None = None
    topic: str | None = None
    concept: str | None = None
    hook: str | None = None  # C6
    key_points: list[str] = []  # hidden; sending them would leak the answer
    rephrase: str | None = None
    difficulty: int
    rung: int

    def public(self, audio_mp3: bytes | None) -> Turn:
        return Turn(
            text=self.text,
            audio_mp3=audio_mp3,
            kind=self.kind,
            silence_plan=self.silence_plan,
            remaining_s=self.remaining_s,
            done=self.done,
        )
