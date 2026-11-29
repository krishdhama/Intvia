"""Resume parsing, the CLI, and every LLM node falling back when the provider is down."""

import io
import zipfile
from pathlib import Path
from typing import Any

import pymupdf
import pytest
from engine_helpers import ANSWER, SAMPLES, jd, resume, rig

from intvia import cli
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.documents import UnreadableDocument, extract_text, sniff
from intvia.events import AnswerEvent, ControlEvent, SilenceEvent
from intvia.providers.base import ProviderError


@pytest.mark.parametrize("ext", ["pdf", "docx"])
def test_samples_parse(ext: str) -> None:
    text = extract_text(resume("sde2", ext))
    assert "Project: Shipment Events" in text and "(fictional)" in text


def _zip(name: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, "x")
    return buf.getvalue()


def test_sniff_by_magic_bytes() -> None:
    assert sniff(b"%PDF-1.7 ...") == "pdf"
    assert sniff(_zip("word/document.xml")) == "docx"
    assert sniff(_zip("xl/workbook.xml")) is None  # a ZIP that is not DOCX
    assert sniff(b"PK\x03\x04 broken zip") is None
    assert sniff(b"MZ\x90\x00 an exe renamed to .pdf") is None


def test_unreadable_documents() -> None:
    blank = pymupdf.open()  # type: ignore[no-untyped-call]
    blank.new_page()
    with pytest.raises(UnreadableDocument, match="no extractable text"):
        extract_text(blank.tobytes())  # type: ignore[no-untyped-call]  # scanned PDF: no text
    with pytest.raises(UnreadableDocument, match="could not parse docx"):
        extract_text(_zip("word/document.xml"))
    with pytest.raises(UnreadableDocument, match="not a PDF or DOCX"):
        extract_text(b"hello")


def test_parse_line() -> None:
    assert cli.parse_line("/silence", 0) == SilenceEvent(phase="pre_answer", seconds=12, rung=1)
    assert cli.parse_line("/SILENCE", 3).rung == 3  # type: ignore[union-attr]
    assert cli.parse_line(" /skip ", 0) == ControlEvent(action="skip")
    assert cli.parse_line("  my answer ", 0) == AnswerEvent(text="my answer")


def test_cli_fake_run_writes_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    lines = iter([ANSWER, "/silence", "/silence", "/silence", "/repeat", ANSWER, "/end"])
    monkeypatch.setattr("builtins.input", lambda: next(lines))
    sample = [str(SAMPLES / "resume_sde1.pdf"), "--jd", str(SAMPLES / "jd_sde1.txt")]
    code = cli.main(["--fake", "--resume", *sample,
                     "--level", "sde1", "--out", str(tmp_path)])  # fmt: skip
    out = capsys.readouterr().out
    assert code == 0 and "Interviewer (greeting)" in out and "Interviewer (nudge)" in out
    assert "Report written to" in out and len(list(tmp_path.glob("report-*.json"))) == 1


def test_cli_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    args = [
        "--resume",
        str(SAMPLES / "resume_sde1.pdf"),
        "--jd",
        str(SAMPLES / "jd_nurse.txt"),
        "--level",
        "sde1",
    ]
    assert cli.main([*args, "--fake"]) == 1
    assert "Setup failed: unsupported_role" in capsys.readouterr().err
    for var in ("CF_ACCOUNT_ID", "CF_API_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    assert cli.main(args) == 2 and "--fake" in capsys.readouterr().err
    monkeypatch.setattr("builtins.input", lambda: (_ for _ in ()).throw(EOFError))
    good = [*args[:3], str(SAMPLES / "jd_sde1.txt"), *args[4:], "--fake"]
    assert cli.main(good) == 1 and "stopped" in capsys.readouterr().err


class DownLLM:
    """Every call fails as if Workers AI were unreachable."""

    def chat(self, *a: Any, **kw: Any) -> Any:
        raise ProviderError("down")


def test_every_llm_node_survives_a_provider_outage(
    policy: PolicyConfig, levels: LevelsConfig
) -> None:
    r = rig(policy, levels)
    r.start()  # setup with the working fake brain
    r.engine.deps.llm = DownLLM()  # every node shares these deps
    turn = r.engine.send(r.sid, AnswerEvent(text=ANSWER))  # default analysis, fallback question
    assert turn.text
    r.engine.send(r.sid, AnswerEvent(text=ANSWER))  # a scored answer on the first topic
    r.engine.send(r.sid, ControlEvent(action="end"))
    report = r.reports[r.sid]
    assert report.strengths == [] and report.dimensions[0].justification == "Narrative unavailable"


def test_setup_with_provider_down(policy: PolicyConfig, levels: LevelsConfig) -> None:
    from intvia.engine import InterviewEngine, SetupError
    from intvia.providers import Providers

    r = rig(policy, levels)
    eng = InterviewEngine(policy, levels, Providers(DownLLM(), r.stt, r.tts), background=False)
    with pytest.raises(SetupError, match="provider_unavailable"):
        eng.start(resume(), "r.pdf", jd(), "sde1", session_id=r.sid)
