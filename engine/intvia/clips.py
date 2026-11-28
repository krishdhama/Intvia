"""Fixed-line clips: names for every pre-voiced line in policy.yaml (TDD §3.8, §6.2).

gen_clips.py writes <name>.mp3 to engine/assets/clips/ and frontend/public/clips/;
the speak node refers to them as audio_ref "clip:<name>" and never stores them.
"""

from pathlib import Path

from intvia.config.models import LinesCfg

ENGINE_CLIPS = Path(__file__).resolve().parents[1] / "assets" / "clips"
FRONTEND_CLIPS = Path(__file__).resolve().parents[2] / "frontend" / "public" / "clips"
PREFIX = "clip:"
# [ASSUMPTION] wording of the /check voice sample (TDD §6.2 "device-check sentence").
DEVICE_CHECK = (
    "This is how your interviewer will sound. If you can hear this clearly, you're ready."
)


def clip_lines(lines: LinesCfg) -> dict[str, str]:
    """Clip name -> text, for every fixed line plus the device-check sentence."""
    named = {
        "nudge1": lines.nudge1,
        "move_on": lines.move_on,
        "backchannel": lines.backchannel,
        "cut_off": lines.cut_off,
        "wrap": lines.wrap,
        "greeting": lines.greeting,
        "closing": lines.closing,
        "fallback_lateral": lines.fallback_lateral,
        "device_check": DEVICE_CHECK,
    }
    named |= {f"ack_{i}": text for i, text in enumerate(lines.acknowledgements, start=1)}
    return named


def clip_ref(text: str, lines: LinesCfg) -> str | None:
    """`clip:<name>` when `text` is exactly a fixed line, else None (voice it with TTS)."""
    return next((PREFIX + n for n, t in clip_lines(lines).items() if t == text), None)


def clip_path(ref: str) -> Path | None:
    """The MP3 path for a `clip:` ref, or None for any other ref."""
    return ENGINE_CLIPS / f"{ref.removeprefix(PREFIX)}.mp3" if ref.startswith(PREFIX) else None
