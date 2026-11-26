"""Dimension scores, overall score and label, computed in code (TDD §3.12, FR-37)."""

import math
from collections.abc import Iterator
from typing import Literal

from pydantic import BaseModel

from intvia.config.models import Dimension, LevelProfile, ScoringCfg
from intvia.logic.signals import norm
from intvia.schemas import Ratings

Label = Literal["Ready", "Almost there", "Needs practice"]


class RatedAnswer(BaseModel):
    """One scored exchange (incl. no-answers) as the report sees it."""

    difficulty: int
    ratings: Ratings
    C: float  # confidence signal, gives the communication rating
    skipped: bool = False  # listed in the report, never rated


class ScoreSummary(BaseModel):
    dimensions: dict[Dimension, float]  # 1-5, applicable dimensions only
    overall: int  # 0-100
    label: Label


def communication(c: float) -> float:
    """Communication rating = 1 + 4·C."""
    return 1 + 4 * c


def no_answer_ratings(resume_topic: bool) -> Ratings:
    """A no-answer is rated 1 on every applicable dimension (its C = 0 gives communication 1)."""
    return Ratings(correctness=1, depth=1, problem_solving=1, ownership=1 if resume_topic else None)


def _dimension_ratings(answer: RatedAnswer) -> Iterator[tuple[Dimension, float]]:
    r = answer.ratings
    yield "correctness", r.correctness
    yield "depth", r.depth
    yield "problem_solving", r.problem_solving
    yield "communication", communication(answer.C)
    if r.ownership is not None:
        yield "ownership", r.ownership


def answer_rating(answer: RatedAnswer) -> float:
    """The per-question rating: mean of the answer's applicable dimension ratings."""
    values = [v for _, v in _dimension_ratings(answer)]
    return sum(values) / len(values)


def round_half_up(x: float) -> int:
    """Python's round() rounds 62.5 to 62; scores round half up (A-13)."""
    return math.floor(x + 0.5)


def label(overall: float, cfg: ScoringCfg) -> Label:
    if overall >= cfg.labels.ready:
        return "Ready"
    if overall >= cfg.labels.almost:
        return "Almost there"
    return "Needs practice"


def summarize(answers: list[RatedAnswer], level: LevelProfile, cfg: ScoringCfg) -> ScoreSummary:
    """w_i = difficulty_i / band middle; dim_d = weighted mean; overall renormalises over the
    dimensions that have at least one rating (ownership drops out with no resume answers)."""
    num: dict[Dimension, float] = {}
    den: dict[Dimension, float] = {}
    for answer in answers:
        if answer.skipped:
            continue
        w = answer.difficulty / level.band_middle
        for dim, rating in _dimension_ratings(answer):
            num[dim] = num.get(dim, 0.0) + w * rating
            den[dim] = den.get(dim, 0.0) + w
    weights = cfg.dimension_weights
    dims = {d: num[d] / den[d] for d in weights if d in num}
    if not dims:  # nothing rated (A-13)
        return ScoreSummary(dimensions={}, overall=0, label="Needs practice")
    raw = 100 * sum(weights[d] * norm(v) for d, v in dims.items()) / sum(weights[d] for d in dims)
    overall = round_half_up(raw)
    return ScoreSummary(dimensions=dims, overall=overall, label=label(overall, cfg))
