import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from intvia.config.loader import load_levels, load_policy
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.db import migrate


@pytest.fixture(scope="session")
def policy() -> PolicyConfig:
    return load_policy()


@pytest.fixture(scope="session")
def levels() -> LevelsConfig:
    return load_levels()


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
