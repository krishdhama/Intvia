"""Answer signals K, A, S, F, L, C, P and the topic score (TDD §3.4)."""

import re

from intvia.config.models import KPart, PolicyConfig, SignalsCfg
from intvia.events import SpeechTimeline
from intvia.schemas import AnswerAnalysis, Signals, TopicState


def norm(rating: float) -> float:
    """Map a 1-5 rating to 0-1."""
    return (rating - 1) / 4


def clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def knowledge(analysis: AnswerAnalysis, n_key_points: int, cfg: SignalsCfg) -> float:
    """K. Without key points, coverage drops out and the other weights renormalise (A-8)."""
    parts: dict[KPart, float] = {
        "correctness": norm(analysis.ratings.correctness),
        "depth": norm(analysis.ratings.depth),
    }
    if n_key_points > 0:
        # LLM output: ignore duplicate and out-of-range indexes.
        covered = {i for i in analysis.key_points_covered if 0 <= i < n_key_points}
        parts["coverage"] = len(covered) / n_key_points
    weights = {k: cfg.k_weights[k] for k in parts}
    return sum(weights[k] * v for k, v in parts.items()) / sum(weights.values())


def count_fillers(transcript: str, filler_words: list[str]) -> int:
    """Whole-word, case-insensitive count; multi-word fillers match across any whitespace."""
    if not filler_words:
        return 0
    # Longest first, so a multi-word filler wins over a shorter overlapping one.
    alternatives = sorted(filler_words, key=len, reverse=True)
    escaped = (re.escape(w).replace(r"\ ", r"\s+") for w in alternatives)
    pattern = r"\b(?:" + "|".join(escaped) + r")\b"
    return len(re.findall(pattern, transcript, flags=re.IGNORECASE))


def fluency(timeline: SpeechTimeline | None, transcript: str, cfg: SignalsCfg) -> float:
    """F. Typed answers (no timeline, or no speech segments) use the typed default."""
    if timeline is None or not timeline.segments:
        return cfg.typed_default_F
    fl = cfg.fluency
    duration = timeline.segments[-1].end_ts - timeline.segments[0].start_ts
    if duration > 0:
        pause_ratio = sum(timeline.pauses) / duration
        fpm = count_fillers(transcript, fl.filler_words) / (duration / 60)
    else:
        pause_ratio = fpm = 0.0
    longest = max(timeline.pauses, default=0.0)
    penalty = (
        fl.weights["pause_ratio"] * min(pause_ratio / fl.pause_ratio_cap, 1)
        + fl.weights["longest_pause"] * min(longest / fl.longest_pause_cap_s, 1)
        + fl.weights["fillers"] * min(fpm / fl.fillers_per_min_cap, 1)
    )
    return clamp01(1 - penalty)


def latency(
    timeline: SpeechTimeline | None,
    think_time_s: float,
    nudge_gap_s: float,
    nudges: int,
    cfg: SignalsCfg,
) -> float:
    """L. Thinking out loud counts as speaking; no first speech uses the typed default (A-9)."""
    if timeline is None or timeline.first_speech_ts is None:
        return cfg.typed_default_L
    lat = cfg.latency
    late = max(0.0, (timeline.first_speech_ts - timeline.question_end_ts) - think_time_s)
    late_part = lat.late_weight * min(late / (lat.late_scale_gaps * nudge_gap_s), 1)
    return clamp01(1 - late_part - lat.penalty_per_nudge * nudges)


def compute(
    analysis: AnswerAnalysis,
    n_key_points: int,
    timeline: SpeechTimeline | None,
    transcript: str,
    think_time_s: float,
    nudges: int,
    cfg: PolicyConfig,
) -> Signals:
    """All signals for one scored answer."""
    sc = cfg.signals
    k = knowledge(analysis, n_key_points, sc)
    a = norm(analysis.assertiveness)
    s = norm(analysis.specificity)
    f = fluency(timeline, transcript, sc)
    lat = latency(timeline, think_time_s, cfg.silence.nudge_gap_s, nudges, sc)
    cw = sc.confidence_weights
    c = cw["A"] * a + cw["F"] * f + cw["L"] * lat + cw["S"] * s
    p = sc.performance_weights["K"] * k + sc.performance_weights["C"] * c
    return Signals(K=k, A=a, F=f, L=lat, S=s, C=c, P=p)


def no_answer() -> Signals:
    """Silence rung 3: every signal is 0 (A-10); enters the controller as P = 0."""
    return Signals(K=0, A=0, F=0, L=0, S=0, C=0, P=0)


def record_scored(state: TopicState, p: float, alpha: float) -> TopicState:
    """Fold one scored answer (incl. no-answers) into the topic: EMA, turns, deepest rung."""
    ema = p if state.score_ema is None else alpha * p + (1 - alpha) * state.score_ema
    return state.model_copy(
        update={
            "score_ema": ema,
            "turns": state.turns + 1,
            "scored": state.scored + 1,
            "deepest_rung": max(state.deepest_rung, state.rung),
        }
    )
