"""Pre-voice every fixed line in policy.yaml with MeloTTS (TDD §3.8, §6.2).

    uv run python engine/scripts/gen_clips.py [--force]

Writes <name>.mp3 to engine/assets/clips/ (baked into the server image) and
frontend/public/clips/ (served by Pages). Existing files are kept unless --force.
About 20 short clips, a few neurons in total. Exits 2 without CF_* env vars.
"""

import argparse
import sys

from _common import providers_or_exit

from intvia.clips import ENGINE_CLIPS, FRONTEND_CLIPS, clip_lines
from intvia.providers.base import Usage
from intvia.quota import neurons


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pre-voice the fixed lines")
    ap.add_argument("--force", action="store_true", help="re-voice clips that already exist")
    args = ap.parse_args(argv)
    usage: list[Usage] = []
    p, cfg = providers_or_exit(usage)
    for folder in (ENGINE_CLIPS, FRONTEND_CLIPS):
        folder.mkdir(parents=True, exist_ok=True)
    for name, text in clip_lines(cfg.lines).items():
        targets = [d / f"{name}.mp3" for d in (ENGINE_CLIPS, FRONTEND_CLIPS)]
        if not args.force and all(t.exists() for t in targets):
            print(f"skip  {name}")
            continue
        mp3 = p.tts.synthesize(text, node="gen_clips")
        for t in targets:
            t.write_bytes(mp3)
        print(f"wrote {name} ({len(mp3)} bytes)")
    print(f"neurons (estimated): {sum(neurons(u, cfg.quota.rates) for u in usage):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
