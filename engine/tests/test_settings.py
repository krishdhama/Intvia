import pytest

from intvia.config.loader import MissingSettingError, Settings, require


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CF_ACCOUNT_ID", "CF_API_TOKEN", "LLM_MODEL", "PORT"):
        monkeypatch.delenv(name, raising=False)


def test_defaults_load_without_env_file() -> None:
    settings = Settings(_env_file=None)
    assert settings.llm_model == "@cf/google/gemma-4-26b-a4b-it"
    assert settings.port == 10000
    assert settings.cf_api_token is None


def test_require_names_every_missing_var() -> None:
    with pytest.raises(MissingSettingError) as err:
        require(Settings(_env_file=None), "CF_ACCOUNT_ID", "CF_API_TOKEN")
    assert "CF_ACCOUNT_ID, CF_API_TOKEN" in str(err.value)


def test_require_returns_values_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CF_ACCOUNT_ID", "acc")
    monkeypatch.setenv("CF_API_TOKEN", "tok")
    assert require(Settings(_env_file=None), "CF_ACCOUNT_ID", "CF_API_TOKEN") == ("acc", "tok")


def test_empty_env_value_falls_back_to_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_MODEL", "")
    assert Settings(_env_file=None).llm_model == "@cf/google/gemma-4-26b-a4b-it"
