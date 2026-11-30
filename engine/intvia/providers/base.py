"""Types shared by every provider: usage records and errors (TDD §3.11, §8)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

UsageKind = Literal["llm", "stt", "tts"]


@dataclass(frozen=True)
class Usage:
    """One model call, for the quota (§8). Units: tokens for llm, audio seconds otherwise."""

    kind: UsageKind
    node: str
    in_tokens: int = 0
    out_tokens: int = 0
    audio_s: float = 0.0


UsageSink = Callable[[Usage], None]


def ignore_usage(_: Usage) -> None:
    """Default sink: accounting is optional (CLI, tests)."""


class ProviderError(RuntimeError):
    """A model call failed after retries. `quota` is True for 429 / quota errors."""

    def __init__(self, message: str, *, quota: bool = False) -> None:
        super().__init__(message)
        self.quota = quota


def speech_seconds(text: str) -> float:
    """Spoken length estimate for TTS accounting.
    shortcut: 2.5 words/s; replace with the MP3 duration once M0 shows MeloTTS's bitrate."""
    return len(text.split()) / 2.5
