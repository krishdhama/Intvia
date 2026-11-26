import itertools

import pytest

from intvia.config.models import PolicyConfig
from intvia.events import SpeechSegment, SpeechTimeline
from intvia.logic import signals
from intvia.schemas import AnswerAnalysis, Ratings, TopicState

APPROX = 1e-4


def _analysis(
    correctness: int = 4, depth: int = 3, covered: list[int] | None = None, a: int = 4, s: int = 2
) -> AnswerAnalysis:
    return AnswerAnalysis(
        intent="answer",
        ratings=Ratings(correctness=correctness, depth=depth, problem_solving=3),
        key_points_covered=[0, 1] if covered is None else covered,
        assertiveness=a,
        specificity=s,
    )


def _timeline(
    first: float | None = 105, segments: list[tuple[float, float]] | None = None
) -> SpeechTimeline:
    segs = [SpeechSegment(start_ts=a, end_ts=b) for a, b in (segments or [])]
    pauses = [b.start_ts - a.end_ts for a, b in itertools.pairwise(segs)]
    return SpeechTimeline(question_end_ts=100, first_speech_ts=first, segments=segs, pauses=pauses)


@pytest.mark.parametrize(("rating", "expected"), [(1, 0.0), (3, 0.5), (5, 1.0)])
def test_norm(rating: int, expected: float) -> None:
    assert signals.norm(rating) == expected


@pytest.mark.parametrize(("x", "expected"), [(-0.2, 0.0), (0.4, 0.4), (1.3, 1.0)])
def test_clamp01(x: float, expected: float) -> None:
    assert signals.clamp01(x) == expected


def test_knowledge_equal_thirds(policy: PolicyConfig) -> None:
    # norm(4)=0.75, norm(3)=0.5, coverage 2/4=0.5
    # 0.3333*0.75 + 0.3333*0.5 + 0.3334*0.5 = 0.249975 + 0.16665 + 0.1667 = 0.583325
    k = signals.knowledge(_analysis(), 4, policy.signals)
    assert k == pytest.approx(0.583325, abs=APPROX)


def test_knowledge_without_key_points_renormalises(policy: PolicyConfig) -> None:
    # (0.3333*0.75 + 0.3333*0.5) / 0.6666 = 0.625
    assert signals.knowledge(_analysis(), 0, policy.signals) == pytest.approx(0.625, abs=APPROX)


def test_knowledge_ignores_bad_indexes(policy: PolicyConfig) -> None:
    # covered {0} only (duplicate 0 and out-of-range 7, -1 dropped) -> coverage 1/4
    k = signals.knowledge(
        _analysis(correctness=1, depth=1, covered=[0, 0, 7, -1]), 4, policy.signals
    )
    assert k == pytest.approx(0.3334 * 0.25, abs=APPROX)


def test_count_fillers_whole_words_and_phrases(policy: PolicyConfig) -> None:
    text = "Um, UM... the umbrella is sort of, kind  of\nbroken, you know"
    # um, UM, sort of, kind  of (any whitespace), you know; "umbrella" is not "um"
    assert signals.count_fillers(text, policy.signals.fluency.filler_words) == 5
    assert signals.count_fillers(text, []) == 0


@pytest.mark.parametrize("timeline", [None, SpeechTimeline(question_end_ts=0, first_speech_ts=3)])
def test_fluency_typed_default(policy: PolicyConfig, timeline: SpeechTimeline | None) -> None:
    assert signals.fluency(timeline, "um um", policy.signals) == 0.6


def test_fluency_formula(policy: PolicyConfig) -> None:
    # segments 0-10 and 12-30: duration 30 s, pauses [2]; fillers um, uh, you know = 3 -> 6/min
    # penalty = 0.5*min(2/30/0.5, 1) + 0.3*min(2/8, 1) + 0.2*min(6/12, 1)
    #         = 0.5*0.13333 + 0.3*0.25 + 0.2*0.5 = 0.066667 + 0.075 + 0.1 = 0.241667
    tl = _timeline(segments=[(0, 10), (12, 30)])
    f = signals.fluency(tl, "um so uh I think, you know, it works", policy.signals)
    assert f == pytest.approx(1 - 0.241667, abs=APPROX)


def test_fluency_zero_duration_is_perfect(policy: PolicyConfig) -> None:
    assert signals.fluency(_timeline(segments=[(5, 5)]), "um", policy.signals) == 1.0


def test_fluency_all_caps_hit_is_zero(policy: PolicyConfig) -> None:
    # pause ratio 20/30 > 0.5, longest pause 20 > 8, fillers 40/min > 12 -> penalty 1.0
    tl = _timeline(segments=[(0, 5), (25, 30)])
    assert signals.fluency(tl, "um " * 20, policy.signals) == 0.0


@pytest.mark.parametrize(
    ("first", "nudges", "expected"),
    [
        (105, 0, 1.0),  # spoke 5 s after the question, inside 12 s think time
        # late = 30 - 12 = 18; 0.5*min(18/24, 1) = 0.375; 1 nudge = 0.25 -> 0.375
        (130, 1, 0.375),
        (400, 3, 0.0),  # 1 - 0.5 - 0.75 < 0 -> clamped
        (None, 2, 0.6),  # no speech onset -> typed default (A-9)
    ],
)
def test_latency(policy: PolicyConfig, first: float | None, nudges: int, expected: float) -> None:
    lat = signals.latency(_timeline(first=first), 12, 12, nudges, policy.signals)
    assert lat == pytest.approx(expected, abs=APPROX)


def test_latency_without_timeline(policy: PolicyConfig) -> None:
    assert signals.latency(None, 12, 12, 0, policy.signals) == 0.6


def test_compute_typed_answer(policy: PolicyConfig) -> None:
    # K = 0.583325 (see above); A = norm(4) = 0.75; S = norm(2) = 0.25; F = L = 0.6 (typed)
    # C = 0.30*0.75 + 0.25*0.6 + 0.20*0.6 + 0.25*0.25 = 0.225 + 0.15 + 0.12 + 0.0625 = 0.5575
    # P = 0.60*0.583325 + 0.40*0.5575 = 0.349995 + 0.223 = 0.572995
    sig = signals.compute(_analysis(), 4, None, "", 12, 0, policy)
    assert (sig.A, sig.S, sig.F, sig.L) == (0.75, 0.25, 0.6, 0.6)
    assert pytest.approx(0.5575, abs=APPROX) == sig.C
    assert pytest.approx(0.572995, abs=APPROX) == sig.P


def test_no_answer_is_all_zero() -> None:
    assert set(signals.no_answer().model_dump().values()) == {0}


def test_record_scored_first_then_ema() -> None:
    ts = TopicState(rung=2)
    first = signals.record_scored(ts, 0.8, 0.5)
    assert (first.score_ema, first.turns, first.scored, first.deepest_rung) == (0.8, 1, 1, 2)
    second = signals.record_scored(first.model_copy(update={"rung": 1}), 0.4, 0.5)
    # 0.5*0.4 + 0.5*0.8 = 0.6; deepest rung stays 2
    assert second.score_ema == pytest.approx(0.6)
    assert (second.turns, second.scored, second.deepest_rung) == (2, 2, 2)
    assert ts.turns == 0  # input not mutated
