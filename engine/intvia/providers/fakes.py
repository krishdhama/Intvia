"""Deterministic providers for tests, the CLI (--fake) and the offline simulator.

Every fake counts its calls, so a test can assert "no LLM call" (NFR-03).
"""

from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from intvia.providers.base import ProviderError, Usage, UsageSink, ignore_usage, speech_seconds
from intvia.providers.llm import LLMReply, Message
from intvia.providers.stt import Transcript

# One silent MPEG-1 Layer III frame (128 kbps, 44.1 kHz): a tiny but valid MP3.
SILENT_MP3 = b"\xff\xfb\x90\x64" + b"\x00" * 413
WEBM_BYTES_PER_S = 4000  # 32 kbps Opus, the browser's recording rate (TDD §6.2)

ScriptItem = BaseModel | str  # a str is sent as raw text, e.g. to test invalid output
Responder = Callable[[list[Message]], ScriptItem]


@dataclass(frozen=True)
class LLMCall:
    node: str
    schema: str  # the JSON schema title (the Pydantic model name), or "text"
    temperature: float
    messages: list[Message]


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)  # TDD §8 estimate when usage is missing


class ScriptedLLM:
    """Replies per schema: queued items first, then a responder, else LookupError."""

    def __init__(
        self,
        responders: dict[str, Responder] | None = None,
        on_usage: UsageSink = ignore_usage,
    ) -> None:
        self.queues: dict[str, deque[ScriptItem]] = defaultdict(deque)
        self.responders = dict(responders or {})
        self.calls: list[LLMCall] = []
        self.on_usage = on_usage

    def queue(self, schema: str | type[BaseModel], *items: ScriptItem) -> None:
        name = schema if isinstance(schema, str) else schema.__name__
        self.queues[name].extend(items)

    def calls_for(self, node: str) -> list[LLMCall]:
        return [c for c in self.calls if c.node == node]

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float,
        json_schema: dict[str, Any] | None,
        node: str,
    ) -> LLMReply:
        name = str(json_schema.get("title", "text")) if json_schema else "text"
        self.calls.append(LLMCall(node, name, temperature, list(messages)))
        if self.queues[name]:
            item = self.queues[name].popleft()
        elif name in self.responders:
            item = self.responders[name](messages)
        else:
            raise LookupError(f"ScriptedLLM has no reply for schema {name!r} (node {node})")
        text = item.model_dump_json() if isinstance(item, BaseModel) else item
        prompt = "".join(m["content"] for m in messages)
        reply = LLMReply(text=text, in_tokens=_tokens(prompt), out_tokens=_tokens(text))
        self.on_usage(Usage("llm", node, reply.in_tokens, reply.out_tokens))
        return reply


class FakeSTT:
    """A fixed transcript, or the audio bytes echoed as UTF-8. `fail=True`: Whisper is down."""

    def __init__(
        self, text: str | None = None, *, fail: bool = False, on_usage: UsageSink = ignore_usage
    ) -> None:
        self.text = text
        self.fail = fail
        self.calls = 0
        self.on_usage = on_usage

    def transcribe(self, audio: bytes, *, initial_prompt: str, node: str) -> Transcript:
        self.calls += 1
        if self.fail:
            raise ProviderError("fake STT failure", quota=True)
        text = self.text if self.text is not None else audio.decode("utf-8", errors="replace")
        audio_s = len(audio) / WEBM_BYTES_PER_S
        self.on_usage(Usage("stt", node, audio_s=audio_s))
        return Transcript(text=text, audio_s=audio_s)


class FakeTTS:
    """Returns a tiny valid MP3; `fail=True` simulates a TTS error (the client speaks the text)."""

    def __init__(self, *, fail: bool = False, on_usage: UsageSink = ignore_usage) -> None:
        self.fail = fail
        self.calls = 0
        self.texts: list[str] = []
        self.on_usage = on_usage

    def synthesize(self, text: str, *, node: str) -> bytes:
        self.calls += 1
        self.texts.append(text)
        if self.fail:
            raise ProviderError("fake TTS failure")
        self.on_usage(Usage("tts", node, audio_s=speech_seconds(text)))
        return SILENT_MP3
