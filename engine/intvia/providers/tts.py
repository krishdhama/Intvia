"""Text-to-speech provider protocol (TDD §3.11)."""

from typing import Protocol


class TTSProvider(Protocol):
    def synthesize(self, text: str, *, node: str) -> bytes:
        """Return MP3 bytes."""
        ...
