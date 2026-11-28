"""Workers AI clients against httpx.MockTransport: shapes, retries, timeouts, bad bodies."""

import base64
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from intvia.config.models import PolicyConfig
from intvia.providers.base import ProviderError, Usage
from intvia.providers.llm import Message
from intvia.providers.workers_ai import WorkersAI, WorkersAILLM, WorkersAISTT, WorkersAITTS

Handler = Callable[[httpx.Request], httpx.Response]
MSGS: list[Message] = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]


class Recorder:
    def __init__(self, *responses: httpx.Response | Exception) -> None:
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def body(self, i: int = -1) -> Any:
        return json.loads(self.requests[i].content)


def ok(result: Any) -> httpx.Response:
    return httpx.Response(200, json={"result": result, "success": True, "errors": []})


def _client(policy: PolicyConfig, rec: Recorder, sleeps: list[float]) -> WorkersAI:
    return WorkersAI(
        "acct", "tok", policy.llm, transport=httpx.MockTransport(rec), sleep=sleeps.append
    )


def _llm(policy: PolicyConfig, rec: Recorder, usage: list[Usage] | None = None) -> WorkersAILLM:
    sink = (usage if usage is not None else []).append
    return WorkersAILLM(
        _client(policy, rec, []), "@cf/qwen/qwen3-30b-a3b-fp8", thinking=False, on_usage=sink
    )


def test_llm_openai_shape_with_usage(policy: PolicyConfig) -> None:
    rec = Recorder(
        ok(
            {
                "choices": [{"message": {"content": '{"a": 1}'}}],
                "usage": {"prompt_tokens": 120, "completion_tokens": 30},
            }
        )
    )
    usage: list[Usage] = []
    reply = _llm(policy, rec, usage).chat(
        MSGS, temperature=0.0, json_schema={"title": "X"}, node="analyze_answer"
    )
    assert (reply.text, reply.in_tokens, reply.out_tokens) == ('{"a": 1}', 120, 30)
    req = rec.requests[0]
    assert str(req.url) == (
        "https://api.cloudflare.com/client/v4/accounts/acct/ai/run/@cf/qwen/qwen3-30b-a3b-fp8"
    )
    assert req.headers["authorization"] == "Bearer tok"
    body = rec.body()
    assert body["messages"][0]["content"] == "sys /no_think"  # thinking off
    assert MSGS[0]["content"] == "sys"  # caller's messages untouched
    assert body["response_format"] == {"type": "json_schema", "json_schema": {"title": "X"}}
    assert (body["temperature"], body["max_tokens"]) == (0.0, 1024)
    assert usage == [Usage("llm", "analyze_answer", 120, 30)]


@pytest.mark.parametrize(
    ("result", "text"),
    [
        ({"response": "plain"}, "plain"),
        ({"response": {"a": 1}}, '{"a": 1}'),
        ({"choices": [{"message": {"content": None}}]}, ""),
    ],
)
def test_llm_other_shapes_estimate_tokens(policy: PolicyConfig, result: Any, text: str) -> None:
    reply = _llm(policy, Recorder(ok(result))).chat(
        [{"role": "user", "content": "x" * 400}], temperature=0.4, json_schema=None, node="n"
    )
    assert (reply.text, reply.in_tokens) == (text, 100)  # chars / 4
    assert reply.out_tokens >= 1


def test_llm_without_schema_or_system_sends_no_extras(policy: PolicyConfig) -> None:
    rec = Recorder(ok({"response": "x"}))
    _llm(policy, rec).chat(
        [{"role": "user", "content": "u"}], temperature=0, json_schema=None, node="n"
    )
    body = rec.body()
    assert "response_format" not in body and body["messages"][0]["content"] == "u"


def test_llm_thinking_on_leaves_prompt(policy: PolicyConfig) -> None:
    rec = Recorder(ok({"response": "x"}))
    llm = WorkersAILLM(_client(policy, rec, []), "m", thinking=True)
    llm.chat(MSGS, temperature=0, json_schema=None, node="n")
    assert rec.body()["messages"][0]["content"] == "sys"


def test_json_mode_failure_retries_without_response_format(policy: PolicyConfig) -> None:
    rec = Recorder(
        httpx.Response(400, json={"errors": [{"message": "JSON Mode couldn't be met"}]}),
        ok({"response": "{}"}),
    )
    reply = _llm(policy, rec).chat(MSGS, temperature=0, json_schema={"title": "X"}, node="n")
    assert reply.text == "{}"
    assert "response_format" in rec.body(0) and "response_format" not in rec.body(1)


def test_llm_result_without_text_fails(policy: PolicyConfig) -> None:
    with pytest.raises(ProviderError, match="neither choices nor response"):
        _llm(policy, Recorder(ok({"other": 1}))).chat(
            MSGS, temperature=0, json_schema=None, node="n"
        )


def test_retries_429_then_5xx_then_succeeds_with_backoff(policy: PolicyConfig) -> None:
    rec = Recorder(httpx.Response(429), httpx.Response(503), ok({"response": "x"}))
    sleeps: list[float] = []
    client = _client(policy, rec, sleeps)
    assert client.result(client.run("m", {})) == {"response": "x"}
    assert sleeps == [1.0, 2.0]  # 2 retries, exponential backoff


def test_timeouts_exhaust_retries(policy: PolicyConfig) -> None:
    rec = Recorder(*[httpx.ReadTimeout("slow")] * 3)
    sleeps: list[float] = []
    with pytest.raises(ProviderError, match="ReadTimeout") as err:
        _client(policy, rec, sleeps).run("m", {})
    assert len(rec.requests) == 3 and not err.value.quota


def test_persistent_429_is_a_quota_error(policy: PolicyConfig) -> None:
    rec = Recorder(*[httpx.Response(429)] * 3)
    with pytest.raises(ProviderError, match="HTTP 429") as err:
        _client(policy, rec, []).run("m", {})
    assert err.value.quota


def test_quota_wording_on_a_4xx_is_a_quota_error_without_retry(policy: PolicyConfig) -> None:
    rec = Recorder(httpx.Response(403, text="daily neuron allocation exceeded"))
    with pytest.raises(ProviderError) as err:
        _llm(policy, rec).chat(MSGS, temperature=0, json_schema={"title": "X"}, node="n")
    assert err.value.quota and len(rec.requests) == 1  # no JSON-mode retry on quota


def test_other_4xx_does_not_retry(policy: PolicyConfig) -> None:
    rec = Recorder(httpx.Response(401, text="bad token"))
    with pytest.raises(ProviderError, match="HTTP 401") as err:
        _client(policy, rec, []).run("m", {})
    assert len(rec.requests) == 1 and not err.value.quota


@pytest.mark.parametrize(
    ("resp", "message"),
    [
        (httpx.Response(200, text="<html>"), "invalid JSON"),
        (httpx.Response(200, json=[1, 2]), "no result"),
        (httpx.Response(200, json={"success": False}), "no result"),
    ],
)
def test_bad_bodies(policy: PolicyConfig, resp: httpx.Response, message: str) -> None:
    client = _client(policy, Recorder(resp), [])
    with pytest.raises(ProviderError, match=message):
        client.result(client.run("m", {}))


def test_stt_payload_and_duration(policy: PolicyConfig) -> None:
    rec = Recorder(
        ok({"text": "  hello there ", "transcription_info": {"duration": 61.5}}),
        ok({"text": "x"}),
    )
    usage: list[Usage] = []
    stt = WorkersAISTT(_client(policy, rec, []), "whisper", on_usage=usage.append)
    out = stt.transcribe(b"\x1a\x45\xdf\xa3", initial_prompt="redis, caching", node="send")
    assert (out.text, out.audio_s) == ("hello there", 61.5)
    assert rec.body(0) == {
        "audio": base64.b64encode(b"\x1a\x45\xdf\xa3").decode(),
        "language": "en",
        "initial_prompt": "redis, caching",
    }
    assert stt.transcribe(b"x" * 8000, initial_prompt="", node="send").audio_s == 2.0
    assert usage[0] == Usage("stt", "send", audio_s=61.5)


def test_stt_without_text_fails(policy: PolicyConfig) -> None:
    stt = WorkersAISTT(_client(policy, Recorder(ok({"vtt": ""})), []), "whisper")
    with pytest.raises(ProviderError, match="no text"):
        stt.transcribe(b"x", initial_prompt="", node="n")


def test_tts_json_and_binary_shapes(policy: PolicyConfig) -> None:
    mp3 = b"\xff\xfb\x90\x64abc"
    rec = Recorder(
        ok({"audio": base64.b64encode(mp3).decode()}),
        httpx.Response(200, content=mp3, headers={"content-type": "audio/mpeg"}),
    )
    usage: list[Usage] = []
    tts = WorkersAITTS(_client(policy, rec, []), "melotts", on_usage=usage.append)
    assert tts.synthesize("one two three four five", node="speak") == mp3
    assert tts.synthesize("x", node="speak") == mp3
    assert rec.body(0) == {"prompt": "one two three four five", "lang": "en"}
    assert usage[0] == Usage("tts", "speak", audio_s=2.0)  # 5 words at 2.5 words/s


def test_tts_without_audio_fails(policy: PolicyConfig) -> None:
    tts = WorkersAITTS(_client(policy, Recorder(ok({"other": 1})), []), "melotts")
    with pytest.raises(ProviderError, match="no audio"):
        tts.synthesize("hi", node="n")
