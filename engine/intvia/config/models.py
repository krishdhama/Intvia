"""Typed, validated views of policy.yaml and levels.yaml (TDD §3.9)."""

from collections.abc import Iterable
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

LevelName = Literal["intern", "sde1", "sde2"]
_TOL = 1e-6


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _check_sum(name: str, weights: Iterable[float]) -> None:
    total = sum(weights)
    if abs(total - 1.0) > _TOL:
        raise ValueError(f"{name} must sum to 1, got {total:.6f}")


class InterviewCfg(_Strict):
    duration_s: int = Field(gt=0)
    warmup_end_s: int = Field(ge=0)
    wrap_remaining_s: int = Field(ge=0)
    overrun_max_s: int = Field(ge=0)
    max_answer_s: int = Field(gt=0)

    @property
    def main_block_s(self) -> int:
        return self.duration_s - self.warmup_end_s - self.wrap_remaining_s


class FluencyCfg(_Strict):
    weights: dict[Literal["pause_ratio", "longest_pause", "fillers"], float]
    pause_ratio_cap: float = Field(gt=0)
    longest_pause_cap_s: float = Field(gt=0)
    fillers_per_min_cap: float = Field(gt=0)
    filler_words: list[str]


class LatencyCfg(_Strict):
    late_weight: float = Field(ge=0)
    late_scale_gaps: float = Field(gt=0)
    penalty_per_nudge: float = Field(ge=0)


KPart = Literal["correctness", "depth", "coverage"]


class SignalsCfg(_Strict):
    k_weights: dict[KPart, float]
    confidence_weights: dict[Literal["A", "F", "L", "S"], float]
    performance_weights: dict[Literal["K", "C"], float]
    topic_ema_alpha: float = Field(gt=0, le=1)
    typed_default_F: float = Field(ge=0, le=1)
    typed_default_L: float = Field(ge=0, le=1)
    fluency: FluencyCfg
    latency: LatencyCfg

    @model_validator(mode="after")
    def _weights_sum_to_one(self) -> Self:
        _check_sum("signals.k_weights", self.k_weights.values())
        _check_sum("signals.confidence_weights", self.confidence_weights.values())
        _check_sum("signals.performance_weights", self.performance_weights.values())
        _check_sum("signals.fluency.weights", self.fluency.weights.values())
        return self


class ConfidentWrongCfg(_Strict):
    k_below: float
    c_at_least: float


class PolicyRulesCfg(_Strict):
    stuck_topic_score: float
    min_scored_for_topic_switch: int = Field(ge=0)
    confident_wrong: ConfidentWrongCfg
    strong_p: float
    probe_s_below: float
    max_scaffolds: int = Field(ge=0)
    max_laterals: int = Field(ge=0)
    max_topic_turns: int = Field(gt=0)
    sde2_ceiling_challenge: bool
    leave_solid_at_ema: float


class DifficultyCfg(_Strict):
    window: int = Field(gt=0)
    raise_above_mean_p: float
    lower_below_mean_p: float
    cooldown_answers: int = Field(ge=0)

    @model_validator(mode="after")
    def _raise_above_lower(self) -> Self:
        if self.raise_above_mean_p <= self.lower_below_mean_p:
            raise ValueError("difficulty.raise_above_mean_p must exceed lower_below_mean_p")
        return self


class MetricsCfg(_Strict):
    success_p: float


class AgendaCfg(_Strict):
    extend_when_pending_le: int = Field(ge=0)
    extend_min_remaining_s: int = Field(ge=0)
    max_extensions: int = Field(ge=0)
    extension_topics: int = Field(gt=0)
    stretch_revisit: bool


class SilenceCfg(_Strict):
    think_base_s: float = Field(ge=0)
    think_per_difficulty_s: float = Field(ge=0)
    think_max_s: float = Field(gt=0)
    nudge_gap_s: float = Field(gt=0)
    eot_check_s: float = Field(gt=0)
    midanswer_backchannel_s: float = Field(gt=0)
    end_of_turn_pause_s: float = Field(gt=0)
    unfinished_endings: list[str]


class LinesCfg(_Strict):
    nudge1: str
    move_on: str
    backchannel: str
    cut_off: str
    wrap: str
    acknowledgements: list[str] = Field(min_length=1)
    greeting: str
    closing: str
    fallback_lateral: str
    fallback_switch: str  # `$topic` is replaced with the topic name


class LabelsCfg(_Strict):
    ready: float
    almost: float

    @model_validator(mode="after")
    def _ready_above_almost(self) -> Self:
        if self.ready <= self.almost:
            raise ValueError("scoring.labels.ready must exceed almost")
        return self


Dimension = Literal["correctness", "depth", "problem_solving", "communication", "ownership"]


class ScoringCfg(_Strict):
    dimension_weights: dict[Dimension, float]
    labels: LabelsCfg
    body_min_face_ratio: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _weights_sum_to_one(self) -> Self:
        _check_sum("scoring.dimension_weights", self.dimension_weights.values())
        return self


class LlmCfg(_Strict):
    temperature_write: float
    temperature_analyze: float
    thinking: bool
    timeout_s: float
    retries: int
    backoff_base_s: float
    reask_on_invalid: int
    context_last_exchanges: int
    summary_every: int
    max_question_words: int
    max_question_sentences: int


class QuotaRatesCfg(_Strict):
    llm_input_per_m_tokens: float
    llm_output_per_m_tokens: float
    stt_per_audio_min: float
    tts_per_audio_min: float


class QuotaCfg(_Strict):
    daily_neurons: int
    min_to_start: int
    reset_utc_hour: int = Field(ge=0, le=23)
    rates: QuotaRatesCfg
    per_ip_active: int
    per_ip_daily: int


class SessionCfg(_Strict):
    resume_window_s: int
    report_ttl_s: int
    cleanup_interval_s: int
    partial_report_min_scored: int


class UploadsCfg(_Strict):
    max_resume_bytes: int
    resume_types: list[str]
    min_jd_chars: int
    max_answer_bytes: int


class PolicyConfig(_Strict):
    version: Literal[1]
    interview: InterviewCfg
    signals: SignalsCfg
    policy: PolicyRulesCfg
    difficulty: DifficultyCfg
    metrics: MetricsCfg
    agenda: AgendaCfg
    silence: SilenceCfg
    lines: LinesCfg
    scoring: ScoringCfg
    llm: LlmCfg
    quota: QuotaCfg
    session: SessionCfg
    uploads: UploadsCfg


RubricDim = Literal["correctness", "depth", "problem_solving", "ownership"]


class LevelProfile(_Strict):
    label: str
    description: str
    typical: str
    band: tuple[int, int]
    max_rung: int = Field(ge=1, le=4)
    split: dict[Literal["resume", "concepts"], float]
    focus: str
    rubric: dict[RubricDim, dict[Literal[1, 3, 5], str]]

    @model_validator(mode="after")
    def _check(self) -> Self:
        lo, hi = self.band
        if not 1 <= lo <= hi <= 5:
            raise ValueError(f"band must satisfy 1 <= lo <= hi <= 5, got {self.band}")
        _check_sum("split", self.split.values())
        if set(self.split) != {"resume", "concepts"}:
            raise ValueError("split needs both resume and concepts")
        if len(self.rubric) != 4 or any(len(a) != 3 for a in self.rubric.values()):
            raise ValueError("rubric needs anchors 1, 3 and 5 for all four dimensions")
        return self

    @property
    def band_middle(self) -> int:
        return (self.band[0] + self.band[1]) // 2


class LevelsConfig(_Strict):
    version: Literal[1]
    rungs: dict[Literal[1, 2, 3, 4], str]
    levels: dict[LevelName, LevelProfile]
    anchors: dict[str, dict[LevelName, str]]

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if len(self.levels) != 3:
            raise ValueError("levels must define intern, sde1 and sde2")
        incomplete = sorted(k for k, v in self.anchors.items() if len(v) != 3)
        if incomplete:
            raise ValueError(f"anchors missing a level: {', '.join(incomplete)}")
        return self
