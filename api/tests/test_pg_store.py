"""Postgres session store (run with TEST_DATABASE_URL; skipped otherwise)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest

from api.store import PostgresSessionStore, ReportRow, SessionRow

pytestmark = pytest.mark.pg
NOW = datetime(2026, 11, 29, 10, tzinfo=UTC)


def test_postgres_session_store(pg_conn: psycopg.Connection[tuple[object, ...]]) -> None:
    store = PostgresSessionStore(pg_conn)
    sid = str(uuid.uuid4())
    store.create(SessionRow(id=sid, ip_hash="h", level="sde1", status="preparing", created_at=NOW))
    store.update(sid, status="ready", warning="resume_not_software")
    row = store.get(sid)
    assert row is not None and (row.status, row.warning) == ("ready", "resume_not_software")
    assert [r.id for r in store.active_for_ip("h")] == [sid] and len(store.all_sessions()) == 1
    with pytest.raises(ValueError, match="not editable"):
        store.update(sid, ip_hash="x")
    day = date(2026, 11, 29)
    store.count_start("h", day)
    store.count_start("h", day)
    assert store.started_today("h", day) == 2 and store.started_today("h", date(2026, 1, 1)) == 0
    store.drop_ip_days_before(date(2026, 11, 30))
    assert store.started_today("h", day) == 0
    store.save_report(ReportRow(sid, {"header": {"level": "sde1"}}, NOW, NOW + timedelta(hours=24)))
    got = store.get_report(sid)
    assert got is not None and got.report["header"]["level"] == "sde1"
    assert store.expired_reports(NOW + timedelta(hours=25)) == [sid]
    store.delete(sid)
    assert store.get(sid) is None and store.get_report(sid) is None  # cascade
