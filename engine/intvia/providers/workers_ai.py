"""Cloudflare Workers AI REST clients (TDD §3.11). Request shapes: docs read 2026-11-28.

[VERIFY-LIVE] facts are listed with sources in docs/plan/P1-REPORT.md §3:
- POST https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}, Bearer token;
  envelope {result, success, errors, messages}.
- LLM (Gemma 4, D-012): OpenAI-style `messages` in, `choices[0].message.content` + `usage` out;
  also accepts the older `{response}` shape. JSON mode via `response_format`; thinking is turned
  off with `chat_template_kwargs.enable_thinking = false` (measured 2026-11-30: p50 7.9 s -> 1.1 s).
- Whisper: base64 `audio`, `language`, `initial_prompt`; `text` and
  `transcription_info.duration` out.
- Aura-2 (D-012): `text` in; raw audio/mpeg out (base64 `audio` in JSON also accepted).
"""

import base64
import json
import time
from collections.abc import Callable
from typing import Any

import httpx

from intvia.config.models import LlmCfg
from intvia.providers.base import ProviderError, Usage, UsageSink, ignore_usage, speech_seconds
from intvia.providers.llm import LLMReply, Message
from intvia.providers.stt import Transcript

API = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
MAX_TOKENS = 1024
BYTES_PER_AUDIO_S = 4000  # duration fallback: 32 kbps Opus (TDD §6.2)


def _is_quota(status: int, body: str) -> bool:
    """[VERIFY-LIVE] the exact daily-limit error; any 429 or neuron/quota wording counts."""
    low = body.lower()
    return status == 429 or "neuron" in low or "quota" in low


class WorkersAI:
    """Shared HTTP client: 20 s timeout, 2 retries with 1 s / 2 s backoff on network, 429, 5xx."""

    def __init__(
        self,
        account_id: str,
        token: str,
        cfg: LlmCfg,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.account_id = account_id
        self.cfg = cfg
        self.sleep = sleep
        self.http = httpx.Client(
            headers={"Authorization": f"Bearer {token}"},
            timeout=cfg.timeout_s,
            transport=transport,
        )

    def run(self, model: str, payload: dict[str, Any]) -> httpx.Response:
        url = API.format(account=self.account_id, model=model)
        last = ""
        quota = False
        for attempt in range(self.cfg.retries + 1):
            if attempt:
                self.sleep(self.cfg.backoff_base_s * 2 ** (attempt - 1))
            try:
                resp = self.http.post(url, json=payload)
            except httpx.TransportError as exc:  # includes timeouts
                last, quota = f"{type(exc).__name__}", False
                continue
            if resp.status_code < 400:
                return resp
            last, quota = f"HTTP {resp.status_code}", _is_quota(resp.status_code, resp.text)
            if resp.status_code != 429 and resp.status_code < 500:
                break  # other 4xx: retrying will not help
        raise ProviderError(f"Workers AI {model}: {last}", quota=quota)

    def result(self, resp: httpx.Response) -> Any:
        try:
            body = resp.json()
        except json.JSONDecodeError as exc:
            raise ProviderError("Workers AI returned invalid JSON") from exc
        if not isinstance(body, dict) or "result" not in body:
            raise ProviderError("Workers AI response has no result")
        return body["result"]


class WorkersAILLM:
    def __init__(
        self, client: WorkersAI, model: str, *, thinking: bool, on_usage: UsageSink = ignore_usage
    ) -> None:
        self.client = client
        self.model = model
        self.thinking = thinking
        self.on_usage = on_usage

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float,
        json_schema: dict[str, Any] | None,
        node: str,
    ) -> LLMReply:
        msgs: list[Message] = [Message(role=m["role"], content=m["content"]) for m in messages]
        payload: dict[str, Any] = {
            "messages": msgs,
            "temperature": temperature,
            "max_tokens": MAX_TOKENS,
        }
        if not self.thinking:
            payload["chat_template_kwargs"] = {"enable_thinking": False}
        if json_schema is not None:
            payload["response_format"] = {"type": "json_schema", "json_schema": json_schema}
        try:
            resp = self.client.run(self.model, payload)
        except ProviderError as exc:
            if json_schema is None or exc.quota:
                raise
            # "JSON Mode couldn't be met" or JSON mode unsupported: the prompt still asks for
            # JSON and ask_structured validates it, so try once without response_format.
            payload.pop("response_format")
            resp = self.client.run(self.model, payload)
        result = self.client.result(resp)
        text = _llm_text(result)
        usage = result.get("usage") if isinstance(result, dict) else None
        prompt = "".join(m["content"] for m in messages)
        in_tok = int(usage["prompt_tokens"]) if usage else max(1, len(prompt) // 4)
        out_tok = int(usage["completion_tokens"]) if usage else max(1, len(text) // 4)
        self.on_usage(Usage("llm", node, in_tok, out_tok))
        return LLMReply(text=text, in_tokens=in_tok, out_tokens=out_tok)


def _llm_text(result: Any) -> str:
    if isinstance(result, dict) and result.get("choices"):
        content = result["choices"][0].get("message", {}).get("content")
        return content if isinstance(content, str) else ""
    if isinstance(result, dict) and "response" in result:
        response = result["response"]
        return response if isinstance(response, str) else json.dumps(response)
    raise ProviderError("Workers AI LLM result has neither choices nor response")


class WorkersAISTT:
    def __init__(
        self, client: WorkersAI, model: str, *, on_usage: UsageSink = ignore_usage
    ) -> None:
        self.client = client
        self.model = model
        self.on_usage = on_usage

    def transcribe(self, audio: bytes, *, initial_prompt: str, node: str) -> Transcript:
        payload = {
            "audio": base64.b64encode(audio).decode("ascii"),
            "language": "en",
            "initial_prompt": initial_prompt,
        }
        result = self.client.result(self.client.run(self.model, payload))
        if not isinstance(result, dict) or not isinstance(result.get("text"), str):
            raise ProviderError("Whisper result has no text")
        info = result.get("transcription_info") or {}
        audio_s = float(info.get("duration") or len(audio) / BYTES_PER_AUDIO_S)
        self.on_usage(Usage("stt", node, audio_s=audio_s))
        return Transcript(text=result["text"].strip(), audio_s=audio_s)


class WorkersAITTS:
    def __init__(
        self, client: WorkersAI, model: str, *, on_usage: UsageSink = ignore_usage
    ) -> None:
        self.client = client
        self.model = model
        self.on_usage = on_usage

    def synthesize(self, text: str, *, node: str) -> bytes:
        resp = self.client.run(self.model, {"text": text})
        if resp.headers.get("content-type", "").startswith("audio/"):
            mp3 = resp.content
        else:
            result = self.client.result(resp)
            audio = result.get("audio") if isinstance(result, dict) else None
            if not isinstance(audio, str):
                raise ProviderError("TTS result has no audio")
            mp3 = base64.b64decode(audio)
        self.on_usage(Usage("tts", node, audio_s=speech_seconds(text)))
        return mp3
