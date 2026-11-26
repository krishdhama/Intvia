import pytest

from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.logic import scoring
from intvia.logic.scoring import RatedAnswer
from intvia.schemas import Ratings


def _answer(
    difficulty: int, c: int, d: int, ps: int, own: int | None, conf: float, skipped: bool = False
) -> RatedAnswer:
    ratings = Ratings(correctness=c, depth=d, problem_solving=ps, ownership=own)
    return RatedAnswer(difficulty=difficulty, ratings=ratings, C=conf, skipped=skipped)


A1 = _answer(3, 4, 3, 3, None, 0.5)  # concept answer; communication = 1 + 4*0.5 = 3
A2 = _answer(4, 2, 2, 3, 4, 0.75)  # resume answer;  communication = 1 + 4*0.75 = 4


def test_weights_and_overall_hand_computed(policy: PolicyConfig, levels: LevelsConfig) -> None:
    # sde1 band middle = 3 -> w1 = 3/3 = 1, w2 = 4/3; sum of weights = 7/3
    # correctness   = (1*4 + 4/3*2) / (7/3) = (20/3) / (7/3) = 20/7 = 2.857143
    # depth         = (1*3 + 4/3*2) / (7/3) = 17/7 = 2.428571
    # problem_solv. = 3
    # communication = (1*3 + 4/3*4) / (7/3) = 25/7 = 3.571429
    # ownership     = 4 (A2 only)
    # norm: 13/28, 10/28, 0.5, 18/28, 0.75
    # overall = 100 * (0.30*13/28 + 0.25*10/28 + 0.15*0.5 + 0.15*18/28 + 0.15*0.75)
    #         = 100 * (9.1/28 + 0.075 + 0.1125) = 100 * 0.5125 = 51.25 -> 51
    s = scoring.summarize([A1, A2], levels.levels["sde1"], policy.scoring)
    assert s.dimensions == pytest.approx(
        {
            "correctness": 20 / 7,
            "depth": 17 / 7,
            "problem_solving": 3,
            "communication": 25 / 7,
            "ownership": 4,
        }
    )
    assert (s.overall, s.label) == (51, "Needs practice")


def test_renormalises_without_ownership(policy: PolicyConfig, levels: LevelsConfig) -> None:
    # Only A1: norms 0.75, 0.5, 0.5, 0.5 with weights 0.30, 0.25, 0.15, 0.15 (sum 0.85)
    # overall = 100 * (0.225 + 0.125 + 0.075 + 0.075) / 0.85 = 100 * 0.5 / 0.85 = 58.82 -> 59
    s = scoring.summarize([A1], levels.levels["sde1"], policy.scoring)
    assert "ownership" not in s.dimensions
    assert s.overall == 59


def test_skipped_answers_are_not_rated(policy: PolicyConfig, levels: LevelsConfig) -> None:
    skipped = _answer(5, 5, 5, 5, 5, 1.0, skipped=True)
    with_skip = scoring.summarize([A1, skipped], levels.levels["sde1"], policy.scoring)
    assert with_skip == scoring.summarize([A1], levels.levels["sde1"], policy.scoring)


def test_no_answer_rates_one_everywhere(policy: PolicyConfig, levels: LevelsConfig) -> None:
    ratings = scoring.no_answer_ratings(resume_topic=True)
    answer = RatedAnswer(difficulty=3, ratings=ratings, C=0.0)
    assert scoring.answer_rating(answer) == 1
    s = scoring.summarize([answer], levels.levels["sde1"], policy.scoring)
    assert (s.overall, s.label) == (0, "Needs practice")
    assert scoring.no_answer_ratings(resume_topic=False).ownership is None


def test_all_fives_is_ready(policy: PolicyConfig, levels: LevelsConfig) -> None:
    s = scoring.summarize([_answer(2, 5, 5, 5, 5, 1.0)], levels.levels["intern"], policy.scoring)
    assert (s.overall, s.label) == (100, "Ready")


def test_nothing_rated(policy: PolicyConfig, levels: LevelsConfig) -> None:
    s = scoring.summarize([], levels.levels["sde2"], policy.scoring)
    assert (s.dimensions, s.overall, s.label) == ({}, 0, "Needs practice")


@pytest.mark.parametrize(
    ("overall", "expected"),
    [
        (100, "Ready"),
        (80, "Ready"),
        (79, "Almost there"),
        (60, "Almost there"),
        (59, "Needs practice"),
    ],
)
def test_label_edges(policy: PolicyConfig, overall: int, expected: str) -> None:
    assert scoring.label(overall, policy.scoring) == expected


@pytest.mark.parametrize(("x", "expected"), [(62.5, 63), (62.49, 62), (51.25, 51), (0.5, 1)])
def test_round_half_up(x: float, expected: int) -> None:
    assert scoring.round_half_up(x) == expected


def test_answer_rating_is_mean_of_applicable_dimensions() -> None:
    assert scoring.answer_rating(A1) == 3.25  # (4 + 3 + 3 + 3) / 4
    assert scoring.answer_rating(A2) == 3.0  # (2 + 2 + 3 + 4 + 4) / 5
