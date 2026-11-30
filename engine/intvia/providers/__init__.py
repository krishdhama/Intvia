"""Providers, selected by LLM_PROVIDER / STT_PROVIDER / TTS_PROVIDER (TDD §3.11, NFR-13)."""

from dataclasses import dataclass

from intvia.config.loader import Settings, require
from intvia.config.models import PolicyConfig
from intvia.providers.base import UsageSink, ignore_usage
from intvia.providers.fakes import FakeSTT, FakeTTS, ScriptedLLM
from intvia.providers.llm import LLMProvider
from intvia.providers.stt import STTProvider
from intvia.providers.tts import TTSProvider
from intvia.providers.workers_ai import WorkersAI, WorkersAILLM, WorkersAISTT, WorkersAITTS

KNOWN = ("workers_ai", "fake")


@dataclass
class Providers:
    llm: LLMProvider
    stt: STTProvider
    tts: TTSProvider


def build(settings: Settings, cfg: PolicyConfig, on_usage: UsageSink = ignore_usage) -> Providers:
    """Build from env. `fake` gives empty fakes (script the LLM before use).
    Groq, Gemini, OpenRouter and Ollama would plug in here behind the same protocols."""
    choice = (settings.llm_provider, settings.stt_provider, settings.tts_provider)
    unknown = sorted({c for c in choice if c not in KNOWN})
    if unknown:
        raise ValueError(
            f"Unknown provider(s): {', '.join(unknown)}; supported: {', '.join(KNOWN)}"
        )
    client = None
    if "workers_ai" in choice:
        account, token = require(settings, "CF_ACCOUNT_ID", "CF_API_TOKEN")
        client = WorkersAI(account, token, cfg.llm)
    llm: LLMProvider = ScriptedLLM(on_usage=on_usage)
    stt: STTProvider = FakeSTT(on_usage=on_usage)
    tts: TTSProvider = FakeTTS(on_usage=on_usage)
    if client is not None and settings.llm_provider == "workers_ai":
        llm = WorkersAILLM(client, settings.llm_model, thinking=cfg.llm.thinking, on_usage=on_usage)
    if client is not None and settings.stt_provider == "workers_ai":
        stt = WorkersAISTT(client, settings.stt_model, on_usage=on_usage)
    if client is not None and settings.tts_provider == "workers_ai":
        tts = WorkersAITTS(client, settings.tts_model, on_usage=on_usage)
    return Providers(llm=llm, stt=stt, tts=tts)
