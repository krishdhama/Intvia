"""What every node needs: config, providers, the audio store and the clock."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from intvia.audio_store import AudioStore, InMemoryAudioStore
from intvia.config.models import LevelProfile, LevelsConfig, PolicyConfig
from intvia.graph.state import InterviewState
from intvia.logic import timing
from intvia.providers.llm import LLMProvider
from intvia.providers.tts import TTSProvider

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Deps:
    cfg: PolicyConfig
    levels: LevelsConfig
    llm: LLMProvider
    tts: TTSProvider
    audio: AudioStore = field(default_factory=InMemoryAudioStore)
    clock: Clock = utc_now

    def level(self, state: InterviewState) -> LevelProfile:
        return self.levels.levels[state["level"]]

    def elapsed(self, state: InterviewState) -> float:
        return timing.elapsed_s(state.get("started_at"), self.clock())

    def remaining(self, state: InterviewState) -> int:
        return timing.remaining_s(state.get("started_at"), self.clock(), self.cfg.interview)
