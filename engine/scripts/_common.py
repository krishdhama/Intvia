"""Shared bits for the M0 scripts: load config, build real providers, fail clearly without env."""

import sys

from intvia.config.loader import MissingSettingError, Settings, load_policy
from intvia.config.models import PolicyConfig
from intvia.providers import Providers, build
from intvia.providers.base import Usage


def providers_or_exit(usage: list[Usage]) -> tuple[Providers, PolicyConfig]:
    """Real Workers AI providers, or exit 2 with a message naming the missing env vars."""
    cfg = load_policy()
    settings = Settings(
        llm_provider="workers_ai", stt_provider="workers_ai", tts_provider="workers_ai"
    )
    try:
        return build(settings, cfg, on_usage=usage.append), cfg
    except MissingSettingError as exc:
        print(f"Not run: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
