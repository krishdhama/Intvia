"""Body-language aggregation for the report only (TDD §3.12, §6.3; FR-33-FR-35).

Nothing here feeds routing: policy.py and difficulty.py never import this module (FR-34).
"""

from collections.abc import Callable

from pydantic import BaseModel

from intvia.config.models import ScoringCfg
from intvia.schemas import BodyLanguage, BodyMetrics, HeadMovement, Posture

DISCLAIMER = "Approximate; depends on lighting and camera position."
CAMERA_OFF = "Camera was off"
FACE_MISSING = "Face not visible for most of the interview"

HEAD_LOW_BELOW = 0.005  # mean nose-tip displacement per frame (TDD §6.3)
HEAD_MODERATE_BELOW = 0.015
POSTURE_STABLE_BELOW = 1.0  # shifts per minute (TDD §6.3)
POSTURE_SOME_BELOW = 3.0
LOOK_AWAY_PER_MIN_AT_LEAST = 2.0  # A-14
TENSE_SHARE_ABOVE = 0.3  # A-14

# (applies?, tip) in priority order; at most 3 are shown (A-14).
TIP_RULES: list[tuple[Callable[[BodyLanguage, float], bool], str]] = [
    (
        lambda b, _: b.eye_contact_pct < 50,
        "Try placing the camera at eye level and glancing at it when you start an answer.",
    ),
    (
        lambda _, look_per_min: look_per_min >= LOOK_AWAY_PER_MIN_AT_LEAST,
        "Pausing to think is fine; try bringing your eyes back to the camera as you answer.",
    ),
    (
        lambda b, _: b.head_movement == "high",
        "Try keeping your head fairly steady while you speak; small nods are fine.",
    ),
    (
        lambda b, _: b.posture == "frequent shifting",
        "Settle into a comfortable position before you start, so you stay steady in frame.",
    ),
    (
        lambda b, _: b.expression_mix.get("tense", 0.0) > TENSE_SHARE_ABOVE,
        "Relax your shoulders and jaw between questions; a slow breath before answering helps.",
    ),
]
NEUTRAL_TIPS = [
    "Light your face from the front so the camera sees you clearly.",
    "Keep the camera about an arm's length away, with your head and shoulders in frame.",
]


class BodyResult(BaseModel):
    body_language: BodyLanguage | None
    omitted_reason: str | None


def head_band(mean_motion: float) -> HeadMovement:
    if mean_motion < HEAD_LOW_BELOW:
        return "low"
    if mean_motion < HEAD_MODERATE_BELOW:
        return "moderate"
    return "high"


def posture_band(shifts_per_min: float) -> Posture:
    if shifts_per_min < POSTURE_STABLE_BELOW:
        return "stable"
    if shifts_per_min < POSTURE_SOME_BELOW:
        return "some shifting"
    return "frequent shifting"


def aggregate(per_answer: list[BodyMetrics | None], cfg: ScoringCfg) -> BodyResult:
    """Combine per-answer metrics weighted by frames, or say why the section is omitted."""
    metrics = [m for m in per_answer if m is not None]
    if not metrics:
        return BodyResult(body_language=None, omitted_reason=CAMERA_OFF)
    frames = sum(m.frames for m in metrics)
    face = sum(m.face_frames for m in metrics)
    if frames == 0 or face / frames < cfg.body_min_face_ratio:
        return BodyResult(body_language=None, omitted_reason=FACE_MISSING)
    minutes = sum(m.answer_s for m in metrics) / 60
    shifts = sum(m.posture_shifts for m in metrics)
    look_aways = sum(m.look_away_events for m in metrics)
    expr: dict[str, int] = {}
    for m in metrics:
        for kind, count in m.expr.items():
            expr[kind] = expr.get(kind, 0) + count
    expr_total = sum(expr.values())
    body = BodyLanguage(
        face_in_frame_pct=round(100 * face / frames, 1),
        eye_contact_pct=round(100 * sum(m.eye_contact_frames for m in metrics) / frames, 1),
        look_away_events=look_aways,
        head_movement=head_band(sum(m.head_motion_mean * m.frames for m in metrics) / frames),
        posture=posture_band(shifts / minutes if minutes > 0 else 0.0),
        expression_mix={k: v / expr_total for k, v in expr.items()} if expr_total else {},
        tips=[],
        disclaimer=DISCLAIMER,
    )
    look_per_min = look_aways / minutes if minutes > 0 else 0.0
    tips = [tip for applies, tip in TIP_RULES if applies(body, look_per_min)][:3]
    tips += NEUTRAL_TIPS[: max(0, 2 - len(tips))]
    return BodyResult(body_language=body.model_copy(update={"tips": tips}), omitted_reason=None)
