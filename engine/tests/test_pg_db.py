"""Migrations and the Postgres quota store (run with TEST_DATABASE_URL; skipped otherwise)."""

import uuid
from datetime import date

import psycopg
import pytest

from intvia.config.models import PolicyConfig
from intvia.db import migrate
from intvia.providers.base import Usage
from intvia.quota import PostgresQuotaStore, QuotaMeter, neurons

pytestmark = pytest.mark.pg
Conn = psycopg.Connection[tuple[object, ...]]
TABLES = {"sessions", "reports", "turn_audio", "quota_daily", "quota_events", "ip_daily"}


def test_migrations_create_tables_and_are_idempotent(pg_conn: Conn) -> None:
    migrate(pg_conn)  # second run: no error
    rows = pg_conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"
    ).fetchall()
    assert TABLES <= {r[0] for r in rows}


def test_postgres_quota_store(pg_conn: Conn, policy: PolicyConfig) -> None:
    sid = str(uuid.uuid4())
    pg_conn.execute(
        "INSERT INTO sessions (id, ip_hash, level, status) VALUES (%s, 'h', 'sde1', 'in_progress')",
        (sid,),
    )
    store = PostgresQuotaStore(pg_conn)
    day = date(2026, 11, 28)
    u = Usage("llm", "analyze_answer", 3500, 350)
    store.add(day, sid, u, neurons(u, policy.quota.rates))
    store.add(day, None, Usage("stt", "send", audio_s=60), 46.63)
    assert store.used(day) == pytest.approx(26.85375 + 46.63)
    assert store.session_used(sid) == pytest.approx(26.85375)
    assert store.used(date(2026, 1, 1)) == 0 and store.session_used(str(uuid.uuid4())) == 0
    kinds = pg_conn.execute("SELECT kind, units FROM quota_events ORDER BY id").fetchall()
    assert kinds == [("llm", 3850.0), ("stt", 60.0)]
    QuotaMeter(store, policy.quota, sid)(Usage("tts", "speak", audio_s=60))
    assert store.session_used(sid) == pytest.approx(26.85375 + 18.63)


def test_postgres_quota_prune(pg_conn: Conn) -> None:
    store = PostgresQuotaStore(pg_conn)
    store.add(date(2026, 11, 1), None, Usage("stt", "send", audio_s=60), 46.63)
    store.add(date(2026, 11, 20), None, Usage("stt", "send", audio_s=60), 46.63)
    store.prune(date(2026, 11, 13))
    assert store.used(date(2026, 11, 1)) == 0 and store.used(date(2026, 11, 20)) > 0
    assert pg_conn.execute("SELECT count(*) FROM quota_events").fetchone() == (1,)
