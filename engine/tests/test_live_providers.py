"""Real Workers AI calls. Never in CI: `-m real` only, and skipped without credentials.

Run: uv run pytest -m real engine/tests/test_live_providers.py -v  (costs a few neurons)
"""

import pytest

from intvia.config.loader import Settings
from intvia.config.models import PolicyConfig
from intvia.providers import build
from intvia.providers.llm import ask_structured
from intvia.records import AgendaDraft
from intvia.schemas import DomainCheck

pytestmark = pytest.mark.real
SETTINGS = Settings()
if not (SETTINGS.cf_account_id and SETTINGS.cf_api_token):
    pytest.skip("CF_ACCOUNT_ID / CF_API_TOKEN not set", allow_module_level=True)


def test_live_qwen3_structured(policy: PolicyConfig) -> None:
    llm = build(SETTINGS, policy).llm
    out = ask_structured(
        llm,
        [
            {"role": "system", "content": "Reply with JSON only."},
            {
                "role": "user",
                "content": "Is 'Backend engineer, Python and Postgres' a software role? "
                "Give jd_is_software_role, resume_is_software (true), reason.",
            },
        ],
        DomainCheck,
        temperature=0,
        node="live_test",
        default=None,
    )
    assert out.value.jd_is_software_role is True


def test_live_melotts_then_whisper(policy: PolicyConfig) -> None:
    p = build(SETTINGS, policy)
    mp3 = p.tts.synthesize("Caching keeps hot data close to the application.", node="live_test")
    assert len(mp3) > 1000
    text = p.stt.transcribe(mp3, initial_prompt="caching", node="live_test").text.lower()
    assert "cach" in text


def test_live_agenda_schema_is_accepted(policy: PolicyConfig) -> None:
    """JSON-schema mode with a nested schema (VERIFY-LIVE: response_format on Qwen3)."""
    llm = build(SETTINGS, policy).llm
    reply = llm.chat(
        [
            {
                "role": "user",
                "content": "Return one topic named caching, source jd, priority 1, "
                "entry_rung 1, budget_s 300.",
            }
        ],
        temperature=0,
        json_schema=AgendaDraft.model_json_schema(),
        node="live_test",
    )
    assert "caching" in reply.text
