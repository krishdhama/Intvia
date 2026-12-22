"""Env settings (TDD §12) and the policy/levels YAML loaders (TDD §3.9)."""

from pathlib import Path

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

from intvia.config.models import LevelsConfig, PolicyConfig

# Editable install: engine/intvia/config/loader.py -> repo root. A missing .env is ignored.
REPO_ROOT = Path(__file__).resolve().parents[3]


class MissingSettingError(RuntimeError):
    """A feature needs env vars that are not set."""


class Settings(BaseSettings):
    """Defaults are TDD §12's values; `.env.example` itself is empty (D-002)."""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    database_url: str | None = None
    database_url_unpooled: str | None = None
    aws_endpoint_url_s3: str | None = None
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    aws_region: str | None = None
    cf_account_id: str | None = None
    cf_api_token: str | None = None
    llm_provider: str = "workers_ai"
    stt_provider: str = "workers_ai"
    tts_provider: str = "workers_ai"
    llm_model: str = "@cf/google/gemma-4-26b-a4b-it"
    stt_model: str = "@cf/openai/whisper-large-v3-turbo"
    tts_model: str = "@cf/deepgram/aura-2-en"
    port: int = 10000
    allowed_origins: str = "http://localhost:5173"
    ip_hash_salt: str | None = None
    log_level: str = "INFO"


def require(settings: Settings, *names: str) -> tuple[str, ...]:
    """Return the named settings, or fail naming every missing env var."""
    values = [getattr(settings, name.lower()) for name in names]
    missing = [name for name, value in zip(names, values, strict=True) if not value]
    if missing:
        raise MissingSettingError(
            f"Missing required env var(s): {', '.join(missing)}. "
            "Copy .env.example to .env and fill them in (see docs/SETUP-ACCOUNTS.md)."
        )
    return tuple(values)


CONFIG_DIR = Path(__file__).resolve().parent


def _read_yaml(path: Path) -> object:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_policy(path: Path = CONFIG_DIR / "policy.yaml") -> PolicyConfig:
    """Load and validate policy.yaml; raises pydantic.ValidationError on bad config."""
    return PolicyConfig.model_validate(_read_yaml(path))


def load_levels(path: Path = CONFIG_DIR / "levels.yaml") -> LevelsConfig:
    """Load and validate levels.yaml; raises pydantic.ValidationError on bad config."""
    return LevelsConfig.model_validate(_read_yaml(path))
