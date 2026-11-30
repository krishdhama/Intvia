import pytest

from intvia.config.loader import load_levels, load_policy
from intvia.config.models import LevelsConfig, PolicyConfig


@pytest.fixture(scope="session")
def policy() -> PolicyConfig:
    return load_policy()


@pytest.fixture(scope="session")
def levels() -> LevelsConfig:
    return load_levels()
