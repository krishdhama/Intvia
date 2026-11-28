"""M0 smoke test: one real call each to Qwen3, MeloTTS and Whisper (TDD §12, C7).

    uv run python engine/scripts/smoke.py all
    uv run python engine/scripts/smoke.py stt --audio answer.webm   # Whisper format check

Costs a handful of neurons. Exits 2 with a clear message when CF_* env vars are missing.
"""

import argparse
import sys
import time
from pathlib import Path

from _common import providers_or_exit

from intvia.providers import Providers
from intvia.providers.base import ProviderError, Usage
from intvia.providers.llm import Message, ask_structured
from intvia.quota import neurons
from intvia.schemas import DomainCheck

SAMPLE = "Caching keeps frequently read data close to the application, so reads are faster."
PROMPT: list[Message] = [
    {"role": "system", "content": "Reply with JSON only."},
    {
        "role": "user",
        "content": "JD: 'Backend engineer (Python, Postgres)'. Fill jd_is_software_role, "
        "resume_is_software=true and a one-line reason.",
    },
]
MP3_HEADERS = (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")


def smoke_llm(p: Providers) -> bool:
    t = time.perf_counter()
    try:
        out = ask_structured(p.llm, PROMPT, DomainCheck, temperature=0, node="smoke", default=None)
    except (ProviderError, ValueError) as exc:
        print(f"llm  FAIL {exc}")
        return False
    print(f"llm  OK   {time.perf_counter() - t:.2f}s  {out.value.model_dump()}")
    return True


def smoke_tts(p: Providers) -> bytes | None:
    t = time.perf_counter()
    try:
        mp3 = p.tts.synthesize(SAMPLE, node="smoke")
    except ProviderError as exc:
        print(f"tts  FAIL {exc}")
        return None
    header = mp3.startswith(MP3_HEADERS)
    print(f"tts  OK   {time.perf_counter() - t:.2f}s  {len(mp3)} bytes, MP3 header: {header}")
    return mp3


def smoke_stt(p: Providers, audio: bytes, label: str) -> bool:
    t = time.perf_counter()
    try:
        tr = p.stt.transcribe(audio, initial_prompt="caching", node="smoke")
    except ProviderError as exc:
        print(f"stt  FAIL [{label}] rejected or failed: {exc}")
        return False
    print(f"stt  OK   {time.perf_counter() - t:.2f}s  [{label}] accepted: {tr.text!r}")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="M0 smoke test for Workers AI")
    ap.add_argument("target", choices=["llm", "tts", "stt", "all"])
    ap.add_argument("--audio", type=Path, help="audio file for Whisper (e.g. browser webm/opus)")
    args = ap.parse_args(argv)
    usage: list[Usage] = []
    p, cfg = providers_or_exit(usage)
    ok = True
    if args.target in ("llm", "all"):
        ok &= smoke_llm(p)
    mp3 = None
    if args.target in ("tts", "all") or (args.target == "stt" and args.audio is None):
        mp3 = smoke_tts(p)
        ok &= mp3 is not None
    if args.target in ("stt", "all"):
        if args.audio is not None:
            ok &= smoke_stt(p, args.audio.read_bytes(), args.audio.name)
        elif mp3 is not None:
            ok &= smoke_stt(p, mp3, "MeloTTS mp3")
    spent = sum(neurons(u, cfg.quota.rates) for u in usage)
    print(f"neurons used (estimated from policy.yaml rates): {spent:.2f}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
