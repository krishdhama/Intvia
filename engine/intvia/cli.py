"""Text-only interview in the terminal (TDD §2, build prompt M1).

    uv run python -m intvia.cli --resume samples/resume_sde1.pdf --jd samples/jd_sde1.txt \
        --level sde1 [--fake]

Type an answer and press Enter. Commands: /silence (next silence rung), /repeat, /skip, /end.
"""

import argparse
import sys
import uuid
from collections.abc import Callable
from pathlib import Path

from intvia.config.loader import MissingSettingError, Settings, load_levels, load_policy
from intvia.engine import InterviewEngine, SetupError
from intvia.events import AnswerEvent, ControlEvent, SilenceEvent
from intvia.graph.build import checkpointer
from intvia.providers import Providers, build
from intvia.providers.fake_brain import fake_llm
from intvia.providers.fakes import FakeSTT, FakeTTS
from intvia.records import Report

COMMANDS = {"/repeat": "repeat", "/skip": "skip", "/end": "end"}


def parse_line(line: str, silence_rung: int) -> AnswerEvent | SilenceEvent | ControlEvent:
    """One typed line -> an event. /silence climbs rungs 1 -> 2 -> 3 on the same question."""
    cmd = line.strip().lower()
    if cmd == "/silence":
        rung = min(3, silence_rung + 1)
        return SilenceEvent(phase="pre_answer", seconds=12, rung=rung)
    if cmd in COMMANDS:
        return ControlEvent(action=COMMANDS[cmd])
    return AnswerEvent(text=line.strip())


def run(
    engine: InterviewEngine,
    session_id: str,
    resume: bytes,
    jd: str,
    level: str,
    read: Callable[[], str] = lambda: input(),
    write: Callable[[str], None] = print,
) -> None:
    turn = engine.start(resume, "resume", jd, level, session_id=session_id)
    engine.begin(session_id)
    rung = 0
    while True:
        mins, secs = divmod(max(0, turn.remaining_s), 60)
        if turn.text:
            write(f"[{mins:02d}:{secs:02d}] Interviewer ({turn.kind}): {turn.text}")
        if turn.done:
            return
        event = parse_line(read(), rung)
        rung = event.rung if isinstance(event, SilenceEvent) else 0
        turn = engine.send(session_id, event)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Intvia text interview")
    ap.add_argument("--resume", type=Path, required=True)
    ap.add_argument("--jd", type=Path, required=True)
    ap.add_argument("--level", choices=["intern", "sde1", "sde2"], required=True)
    ap.add_argument("--fake", action="store_true", help="offline: scripted LLM, fake STT/TTS")
    ap.add_argument("--out", type=Path, default=Path("reports"), help="folder for the report")
    args = ap.parse_args(argv)
    cfg, levels = load_policy(), load_levels()
    settings = Settings()
    try:
        providers = (
            Providers(fake_llm(cfg, levels), FakeSTT(), FakeTTS())
            if args.fake
            else build(settings, cfg)
        )
    except MissingSettingError as exc:
        print(f"{exc}\nOr run offline with --fake.", file=sys.stderr)
        return 2
    paths: list[Path] = []

    def save(session_id: str, report: Report) -> None:
        args.out.mkdir(parents=True, exist_ok=True)
        path = args.out / f"report-{session_id}.json"
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        paths.append(path)

    engine = InterviewEngine(
        cfg,
        levels,
        providers,
        checkpointer=checkpointer(settings.database_url),
        on_report=save,
        background=False,
    )
    try:
        run(
            engine,
            str(uuid.uuid4()),
            args.resume.read_bytes(),
            args.jd.read_text("utf-8"),
            args.level,
        )
    except SetupError as exc:
        print(f"Setup failed: {exc.code}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nInterview stopped.", file=sys.stderr)
        return 1
    print(f"Report written to {paths[0]}" if paths else "No report was produced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
