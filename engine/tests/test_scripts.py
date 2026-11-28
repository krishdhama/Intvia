"""M0 scripts: exit cleanly without env, and run end to end against fakes (no network)."""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

from intvia import clips
from intvia.config.models import PolicyConfig
from intvia.providers import Providers
from intvia.providers.base import Usage
from intvia.providers.fakes import SILENT_MP3, FakeSTT, FakeTTS, ScriptedLLM
from intvia.schemas import DomainCheck

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


def _load(name: str) -> ModuleType:
    return importlib.import_module(name)


@pytest.mark.parametrize(
    ("script", "argv"), [("smoke", ["all"]), ("latency_probe", []), ("gen_clips", [])]
)
def test_exits_2_with_a_clear_message_without_env(
    script: str,
    argv: list[str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    for var in ("CF_ACCOUNT_ID", "CF_API_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    with pytest.raises(SystemExit) as exc:
        _load(script).main(argv)
    assert exc.value.code == 2
    assert "Missing required env var(s): CF_ACCOUNT_ID, CF_API_TOKEN" in capsys.readouterr().err


def _fakes(
    monkeypatch: pytest.MonkeyPatch, module: ModuleType, policy: PolicyConfig, **kw: bool
) -> Providers:
    llm = ScriptedLLM(
        responders={
            "DomainCheck": lambda _: DomainCheck(jd_is_software_role=True, resume_is_software=True)
        },
        on_usage=lambda u: None,
    )
    llm.responders["text"] = lambda _: '{"text": "ok"}'
    p = Providers(llm=llm, stt=FakeSTT("hello", fail=kw.get("stt_fail", False)), tts=FakeTTS())

    def fake(usage: list[Usage]) -> tuple[Providers, PolicyConfig]:
        usage.append(Usage("llm", "x", 1000, 100))
        return p, policy

    monkeypatch.setattr(module, "providers_or_exit", fake)
    return p


def test_smoke_all_with_fakes(
    monkeypatch: pytest.MonkeyPatch, policy: PolicyConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    smoke = _load("smoke")
    p = _fakes(monkeypatch, smoke, policy)
    assert smoke.main(["all"]) == 0
    out = capsys.readouterr().out
    assert "llm  OK" in out and "MP3 header: True" in out and "accepted: 'hello'" in out
    assert isinstance(p.tts, FakeTTS) and p.tts.calls == 1


def test_smoke_reports_failures(
    monkeypatch: pytest.MonkeyPatch,
    policy: PolicyConfig,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    smoke = _load("smoke")
    _fakes(monkeypatch, smoke, policy, stt_fail=True)
    audio = tmp_path / "answer.webm"
    audio.write_bytes(b"\x1a\x45\xdf\xa3")
    assert smoke.main(["stt", "--audio", str(audio)]) == 1
    assert "stt  FAIL [answer.webm]" in capsys.readouterr().out


def test_latency_probe_with_fakes(
    monkeypatch: pytest.MonkeyPatch, policy: PolicyConfig, capsys: pytest.CaptureFixture[str]
) -> None:
    probe = _load("latency_probe")
    _fakes(monkeypatch, probe, policy)
    assert probe.main(["--runs", "3"]) == 0
    out = capsys.readouterr().out
    assert "| turn |" in out and "run 3:" in out
    assert probe.pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95) == 10


def test_gen_clips_writes_both_folders(
    monkeypatch: pytest.MonkeyPatch, policy: PolicyConfig, tmp_path: Path
) -> None:
    gen = _load("gen_clips")
    p = _fakes(monkeypatch, gen, policy)
    monkeypatch.setattr(gen, "ENGINE_CLIPS", tmp_path / "engine")
    monkeypatch.setattr(gen, "FRONTEND_CLIPS", tmp_path / "frontend")
    assert gen.main([]) == 0
    names = clips.clip_lines(policy.lines)
    assert len(names) == 15  # 8 fixed lines + device check + 6 acknowledgements
    assert (tmp_path / "frontend" / "ack_6.mp3").read_bytes() == SILENT_MP3
    assert isinstance(p.tts, FakeTTS) and p.tts.calls == 15
    assert gen.main([]) == 0 and p.tts.calls == 15  # existing clips are skipped
    assert gen.main(["--force"]) == 0 and p.tts.calls == 30


def test_clip_refs(policy: PolicyConfig) -> None:
    assert clips.clip_ref(policy.lines.nudge1, policy.lines) == "clip:nudge1"
    assert clips.clip_ref(policy.lines.acknowledgements[1], policy.lines) == "clip:ack_2"
    assert clips.clip_ref("A brand new question?", policy.lines) is None
    path = clips.clip_path("clip:greeting")
    assert path is not None and path.name == "greeting.mp3" and path.parent == clips.ENGINE_CLIPS
    assert clips.clip_path("3f2a-question") is None
