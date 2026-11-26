import os

import psycopg
import pytest


@pytest.mark.pg
def test_test_database_answers_select_1() -> None:
    with psycopg.connect(os.environ["TEST_DATABASE_URL"]) as conn:
        row = conn.execute("SELECT 1").fetchone()
    assert row == (1,)
