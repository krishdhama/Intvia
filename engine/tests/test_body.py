from typing import Any

import pytest

from intvia.config.models import PolicyConfig
from intvia.logic import body
from intvia.schemas import BodyMetrics


def _m(**overrides: Any) -> BodyMetrics:
    fields: dict[str, Any] = {
        "frames": 100,
        "face_frames": 100,
        "eye_contact_frames": 80,
        "look_away_events": 0,
        "head_motion_mean": 0.001,
        "posture_shifts": 0,
        "expr": {"neutral": 100},
        "answer_s": 60,
    }
    return BodyMetrics(**(fields | overrides))


@pytest.mark.parametrize("per_answer", [[], [None, None]])
def test_camera_off(policy: PolicyConfig, per_answer: list[BodyMetrics | None]) -> None:
    result = body.aggregate(per_answer, policy.scoring)
    assert (result.body_language, result.omitted_reason) == (None, "Camera was off")


@pytest.mark.parametrize(
    "metrics", [_m(face_frames=40), _m(frames=0, face_frames=0, eye_contact_frames=0)]
)
def test_face_missing(policy: PolicyConfig, metrics: BodyMetrics) -> None:
    result = body.aggregate([metrics], policy.scoring)
    assert result.omitted_reason == "Face not visible for most of the interview"


def test_aggregates_weighted_by_frames(policy: PolicyConfig) -> None:
    a = _m(
        frames=300, face_frames=290, eye_contact_frames=120, look_away_events=3,
        head_motion_mean=0.004, posture_shifts=1,
        expr={"neutral": 200, "positive": 50, "tense": 40},
    )  # fmt: skip
    b = _m(
        eye_contact_frames=80, head_motion_mean=0.02, posture_shifts=4,
        expr={"neutral": 50, "positive": 10, "tense": 40},
    )  # fmt: skip
    result = body.aggregate([a, None, b], policy.scoring)  # None: camera off on one answer
    bl = result.body_language
    assert bl is not None and result.omitted_reason is None
    assert bl.face_in_frame_pct == 97.5  # 390 / 400
    assert bl.eye_contact_pct == 50.0  # 200 / 400
    assert bl.look_away_events == 3
    assert bl.head_movement == "moderate"  # (0.004*300 + 0.02*100) / 400 = 0.008
    assert bl.posture == "some shifting"  # 5 shifts / 2 min = 2.5 per min
    assert bl.expression_mix == pytest.approx(
        {"neutral": 250 / 390, "positive": 60 / 390, "tense": 80 / 390}
    )
    assert bl.disclaimer == "Approximate; depends on lighting and camera position."
    assert bl.tips == body.NEUTRAL_TIPS  # no rule fired, padded to 2


def test_rule_tips_in_priority_order_capped_at_three(policy: PolicyConfig) -> None:
    m = _m(
        eye_contact_frames=30, look_away_events=5, head_motion_mean=0.03,
        posture_shifts=6, expr={"tense": 60, "neutral": 40},
    )  # fmt: skip
    bl = body.aggregate([m], policy.scoring).body_language
    assert bl is not None
    assert bl.tips == [tip for _, tip in body.TIP_RULES[:3]]


def test_one_rule_tip_is_padded_to_two(policy: PolicyConfig) -> None:
    bl = body.aggregate([_m(posture_shifts=4)], policy.scoring).body_language
    assert bl is not None
    assert bl.tips == [body.TIP_RULES[3][1], body.NEUTRAL_TIPS[0]]


def test_zero_length_answers_and_no_expressions(policy: PolicyConfig) -> None:
    bl = body.aggregate([_m(answer_s=0, posture_shifts=9, expr={})], policy.scoring).body_language
    assert bl is not None
    assert (bl.posture, bl.expression_mix) == ("stable", {})


@pytest.mark.parametrize(
    ("motion", "band"), [(0.0, "low"), (0.0049, "low"), (0.005, "moderate"), (0.015, "high")]
)
def test_head_band(motion: float, band: str) -> None:
    assert body.head_band(motion) == band


@pytest.mark.parametrize(
    ("per_min", "band"),
    [(0.0, "stable"), (0.99, "stable"), (1.0, "some shifting"), (3.0, "frequent shifting")],
)
def test_posture_band(per_min: float, band: str) -> None:
    assert body.posture_band(per_min) == band
