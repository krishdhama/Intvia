import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from intvia.config.loader import Settings
from intvia.db import migrate


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("TEST_DATABASE_URL"):
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL not set")
    for item in items:
        if "pg" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _ignore_dotenv(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """A developer's real .env must not leak keys into offline tests (they would hit Cloudflare)."""
    if "real" not in request.keywords:
        monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture
def pg_conn() -> Iterator[psycopg.Connection[tuple[object, ...]]]:
    """A throwaway schema on TEST_DATABASE_URL with the migrations applied; dropped after."""
    schema = f"intvia_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(os.environ["TEST_DATABASE_URL"], autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}".encode())
        conn.execute(f"SET search_path TO {schema}".encode())
        try:
            migrate(conn)
            yield conn
        finally:
            conn.execute(f"DROP SCHEMA {schema} CASCADE".encode())
