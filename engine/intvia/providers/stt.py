"""Speech-to-text provider protocol (TDD §3.11, C7)."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Transcript:
    text: str
    audio_s: float


class STTProvider(Protocol):
    def transcribe(self, audio: bytes, *, initial_prompt: str, node: str) -> Transcript: ...
