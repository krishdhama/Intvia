"""M0 latency probe (TDD §12, C7): p50/p95 of one answered turn over N runs.

    uv run python engine/scripts/latency_probe.py --runs 10 [--audio answer_60s.webm] [--record]

Times Whisper on ~60 s of speech, analyze_answer (~3.5k in / 350 out tokens), write_turn
(~2.5k in / 200 out) and 2 MeloTTS calls. Turn = STT + analyze + write + the slower TTS call
(the graph voices the line and the rephrase in parallel). `--record` appends the result to
docs/DECISIONS.md. Roughly 120 neurons per run. Exits 2 without CF_* env vars.
"""

import argparse
import statistics
import sys
import time
from datetime import date
from pathlib import Path

from _common import providers_or_exit

from intvia.providers import Providers
from intvia.providers.base import Usage
from intvia.providers.llm import Message
from intvia.quota import neurons

REPO = Path(__file__).resolve().parents[2]
SPEECH = (
    "In my last project I added a Redis cache in front of the product service. Reads were "
    "slow because every request hit Postgres, so I cached product details with a five minute "
    "time to live and invalidated the key whenever the product changed. "
) * 6  # about 60 s spoken
FILLER = "The candidate described their project and the trade-offs they considered. " * 300
TTS_LINES = ("You said you cached product details; what happens on a write?", "How fresh is it?")
STEPS = ("stt", "analyze", "write", "tts", "turn")


def pct(values: list[float], q: float) -> float:
    """Nearest-rank percentile (fine for 10 runs)."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def chat(p: Providers, words: int, out_tokens: int, node: str) -> None:
    prompt = " ".join(FILLER.split()[:words])
    msgs: list[Message] = [
        {"role": "system", "content": "You are an interviewer. Reply with JSON only."},
        {"role": "user", "content": f'{prompt} Reply as {{"text": "..."}}, ~{out_tokens} tokens.'},
    ]
    p.llm.chat(msgs, temperature=0.4, json_schema=None, node=node)


def one_turn(p: Providers, audio: bytes) -> dict[str, float]:
    t0 = time.perf_counter()
    p.stt.transcribe(audio, initial_prompt="redis, caching, postgres", node="probe")
    t1 = time.perf_counter()
    chat(p, 2600, 350, "probe_analyze")  # ~3.5k tokens at ~1.3 tokens per word
    t2 = time.perf_counter()
    chat(p, 1900, 200, "probe_write")  # ~2.5k tokens
    t3 = time.perf_counter()
    tts = []
    for line in TTS_LINES:
        s = time.perf_counter()
        p.tts.synthesize(line, node="probe")
        tts.append(time.perf_counter() - s)
    slower = max(tts)
    return {
        "stt": t1 - t0,
        "analyze": t2 - t1,
        "write": t3 - t2,
        "tts": slower,
        "turn": t3 - t0 + slower,
    }


def table(steps: dict[str, list[float]]) -> str:
    rows = [f"| {k} | {statistics.median(v):.2f} | {pct(v, 0.95):.2f} |" for k, v in steps.items()]
    return "| step | p50 s | p95 s |\n|---|---|---|\n" + "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M0 latency probe")
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--audio", type=Path, help="~60 s answer recording (default: MeloTTS speech)")
    ap.add_argument("--record", action="store_true", help="append the result to DECISIONS.md")
    args = ap.parse_args(argv)
    usage: list[Usage] = []
    p, cfg = providers_or_exit(usage)
    audio = args.audio.read_bytes() if args.audio else p.tts.synthesize(SPEECH, node="probe")
    steps: dict[str, list[float]] = {k: [] for k in STEPS}
    for i in range(args.runs):
        for key, value in one_turn(p, audio).items():
            steps[key].append(value)
        print(f"run {i + 1}: turn {steps['turn'][-1]:.2f}s")
    result = table(steps)
    print(result)
    print(f"neurons (estimated): {sum(neurons(u, cfg.quota.rates) for u in usage):.1f}")
    if args.record:
        p50 = statistics.median(steps["turn"])
        verdict = (
            "within NFR-01 (6 s)"
            if p50 <= 6
            else (
                "OVER 6 s. Options: trim context, shorter outputs, a smaller model for "
                "write_turn, or another provider"
            )
        )
        with (REPO / "docs" / "DECISIONS.md").open("a", encoding="utf-8", newline="\n") as f:
            f.write(
                f"\n## D-XXX: M0 latency probe ({date.today()}, {args.runs} runs)\n\n"
                f"- **Result:** p50 turn {p50:.2f} s, {verdict}.\n\n{result}\n"
            )
        print("Appended to docs/DECISIONS.md: give the entry its D-number.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
