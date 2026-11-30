"""Structured output, fakes and provider selection (TDD §3.10-3.11)."""

from typing import Any

import pytest
from pydantic import BaseModel

from intvia.config.loader import MissingSettingError, Settings
from intvia.config.models import PolicyConfig
from intvia.providers import build
from intvia.providers.base import ProviderError, Usage, speech_seconds
from intvia.providers.fakes import SILENT_MP3, FakeSTT, FakeTTS, ScriptedLLM
from intvia.providers.llm import Message, ask_structured, extract_json
from intvia.providers.workers_ai import WorkersAILLM, WorkersAISTT, WorkersAITTS


class Out(BaseModel):
    n: int


MSGS: list[Message] = [{"role": "user", "content": "q"}]


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ('{"n": 1}', '{"n": 1}'),
        ('<think>hmm {"n": 0}</think>\n```json\n{"n": 2}\n```', '{"n": 2}'),
        ('Sure! {"n": 3} hope that helps', '{"n": 3}'),
        ("no json", "no json"),
    ],
)
def test_extract_json(raw: str, clean: str) -> None:
    assert extract_json(raw) == clean


def test_valid_first_time() -> None:
    llm = ScriptedLLM()
    llm.queue(Out, Out(n=1))
    out = ask_structured(llm, MSGS, Out, temperature=0, node="n", default=Out(n=9))
    assert (out.value.n, out.used_default, len(llm.calls)) == (1, False, 1)
    assert llm.calls[0].schema == "Out" and llm.calls[0].temperature == 0


def test_invalid_then_reask_with_the_error() -> None:
    llm = ScriptedLLM()
    llm.queue(Out, '{"n": "x"}', Out(n=2))
    out = ask_structured(llm, MSGS, Out, temperature=0, node="n", default=Out(n=9))
    assert (out.value.n, out.used_default) == (2, False)
    reask = llm.calls[1].messages
    assert reask[1] == {"role": "assistant", "content": '{"n": "x"}'}
    assert "n: Input should be a valid integer" in reask[2]["content"]


def test_invalid_twice_uses_the_default_and_logs(caplog: pytest.LogCaptureFixture) -> None:
    llm = ScriptedLLM()
    llm.queue(Out, "not json", "{}")
    out = ask_structured(llm, MSGS, Out, temperature=0, node="write_turn", default=Out(n=9))
    assert (out.value.n, out.used_default, len(llm.calls)) == (9, True, 2)
    assert caplog.records[-1].message == "llm_default_used"


def test_check_failures_reask_and_no_default_raises() -> None:
    llm = ScriptedLLM()
    llm.queue(Out, Out(n=-1), Out(n=-2))

    def positive(v: Any) -> list[str]:
        return [] if v.n > 0 else ["n must be positive"]

    with pytest.raises(ValueError, match=r"parse_inputs: .*n must be positive"):
        ask_structured(
            llm, MSGS, Out, temperature=0, node="parse_inputs", default=None, check=positive
        )
    assert "n must be positive" in llm.calls[1].messages[-1]["content"]


def test_scripted_llm_responder_lookup_and_usage() -> None:
    usage: list[Usage] = []
    llm = ScriptedLLM(responders={"Out": lambda msgs: Out(n=len(msgs))}, on_usage=usage.append)
    assert llm.chat(MSGS, temperature=0.4, json_schema={"title": "Out"}, node="a").text == '{"n":1}'
    with pytest.raises(LookupError, match="no reply for schema 'text'"):
        llm.chat(MSGS, temperature=0, json_schema=None, node="b")
    assert [c.node for c in llm.calls_for("a")] == ["a"] and len(llm.calls) == 2
    assert usage == [Usage("llm", "a", 1, 1)]


def test_fake_stt() -> None:
    usage: list[Usage] = []
    assert (
        FakeSTT("fixed", on_usage=usage.append)
        .transcribe(b"x" * 4000, initial_prompt="", node="s")
        .text
        == "fixed"
    )
    echo = FakeSTT()
    out = echo.transcribe(b"my answer", initial_prompt="", node="s")
    assert (out.text, echo.calls) == ("my answer", 1)
    assert usage == [Usage("stt", "s", audio_s=1.0)]
    with pytest.raises(ProviderError) as err:
        FakeSTT(fail=True).transcribe(b"", initial_prompt="", node="s")
    assert err.value.quota


def test_fake_tts() -> None:
    tts = FakeTTS()
    mp3 = tts.synthesize("hello there", node="speak")
    assert mp3 == SILENT_MP3 and mp3[:2] == b"\xff\xfb" and len(mp3) == 417  # one MP3 frame
    assert (tts.calls, tts.texts) == (1, ["hello there"])
    with pytest.raises(ProviderError):
        FakeTTS(fail=True).synthesize("x", node="speak")


def test_speech_seconds() -> None:
    assert speech_seconds("a b c d e") == 2.0


def _settings(**kw: Any) -> Settings:
    return Settings(_env_file=None, **kw)


def test_build_fakes(policy: PolicyConfig) -> None:
    p = build(_settings(llm_provider="fake", stt_provider="fake", tts_provider="fake"), policy)
    assert (
        isinstance(p.llm, ScriptedLLM) and isinstance(p.stt, FakeSTT) and isinstance(p.tts, FakeTTS)
    )


def test_build_workers_ai_needs_credentials(policy: PolicyConfig) -> None:
    with pytest.raises(MissingSettingError, match="CF_ACCOUNT_ID, CF_API_TOKEN"):
        build(_settings(cf_account_id=None, cf_api_token=None), policy)
    p = build(_settings(cf_account_id="a", cf_api_token="t"), policy)
    assert isinstance(p.llm, WorkersAILLM) and isinstance(p.stt, WorkersAISTT)
    assert isinstance(p.tts, WorkersAITTS) and p.llm.model == "@cf/google/gemma-4-26b-a4b-it"


def test_build_mixed_and_unknown(policy: PolicyConfig) -> None:
    p = build(_settings(cf_account_id="a", cf_api_token="t", llm_provider="fake"), policy)
    assert isinstance(p.llm, ScriptedLLM) and isinstance(p.stt, WorkersAISTT)
    with pytest.raises(ValueError, match=r"Unknown provider.*groq"):
        build(_settings(llm_provider="groq"), policy)
