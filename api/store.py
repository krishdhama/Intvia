"""Session, report and per-IP rows (TDD §7). In-memory for tests/dev, Postgres in prod."""

import json
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any, Protocol

import psycopg
from psycopg.rows import dict_row

ACTIVE = ("preparing", "ready", "in_progress")


@dataclass(frozen=True)
class SessionRow:
    id: str
    ip_hash: str
    level: str
    status: str  # preparing | ready | in_progress | reporting | done | failed
    created_at: datetime
    error_code: str | None = None
    warning: str | None = None
    started_at: datetime | None = None
    last_event_at: datetime | None = None
    ended_at: datetime | None = None

    @property
    def last_activity(self) -> datetime:
        return self.last_event_at or self.created_at


@dataclass(frozen=True)
class ReportRow:
    session_id: str
    report: dict[str, Any]
    created_at: datetime
    expires_at: datetime


class SessionStore(Protocol):
    def reserve_start(self, row: SessionRow, day: date) -> bool: ...
    def create(self, row: SessionRow) -> None: ...
    def get(self, session_id: str) -> SessionRow | None: ...
    def update(self, session_id: str, **fields: Any) -> None: ...
    def delete(self, session_id: str) -> None: ...
    def active_for_ip(self, ip_hash: str) -> list[SessionRow]: ...
    def all_sessions(self) -> list[SessionRow]: ...
    def started_today(self, ip_hash: str, day: date) -> int: ...
    def count_start(self, ip_hash: str, day: date) -> None: ...
    def save_report(self, row: ReportRow) -> None: ...
    def get_report(self, session_id: str) -> ReportRow | None: ...
    def expired_reports(self, now: datetime) -> list[str]: ...
    def drop_ip_days_before(self, day: date) -> None: ...


class InMemorySessionStore:
    def __init__(self) -> None:
        self.sessions: dict[str, SessionRow] = {}
        self.reports: dict[str, ReportRow] = {}
        self.ip_days: dict[tuple[str, date], int] = {}

    def reserve_start(self, row: SessionRow, day: date) -> bool:
        if row.id in self.sessions:
            return False
        self.create(row)
        self.count_start(row.ip_hash, day)
        return True

    def create(self, row: SessionRow) -> None:
        self.sessions[row.id] = row

    def get(self, session_id: str) -> SessionRow | None:
        return self.sessions.get(session_id)

    def update(self, session_id: str, **fields: Any) -> None:
        self.sessions[session_id] = replace(self.sessions[session_id], **fields)

    def delete(self, session_id: str) -> None:
        self.sessions.pop(session_id, None)
        self.reports.pop(session_id, None)  # ON DELETE CASCADE

    def active_for_ip(self, ip_hash: str) -> list[SessionRow]:
        return [s for s in self.sessions.values() if s.ip_hash == ip_hash and s.status in ACTIVE]

    def all_sessions(self) -> list[SessionRow]:
        return list(self.sessions.values())

    def started_today(self, ip_hash: str, day: date) -> int:
        return self.ip_days.get((ip_hash, day), 0)

    def count_start(self, ip_hash: str, day: date) -> None:
        self.ip_days[(ip_hash, day)] = self.started_today(ip_hash, day) + 1

    def save_report(self, row: ReportRow) -> None:
        self.reports[row.session_id] = row

    def get_report(self, session_id: str) -> ReportRow | None:
        return self.reports.get(session_id)

    def expired_reports(self, now: datetime) -> list[str]:
        return [r.session_id for r in self.reports.values() if r.expires_at < now]

    def drop_ip_days_before(self, day: date) -> None:
        self.ip_days = {k: v for k, v in self.ip_days.items() if k[1] >= day}


COLUMNS = "id, ip_hash, level, status, created_at, error_code, warning, started_at, last_event_at, ended_at"
EDITABLE = {"status", "error_code", "warning", "started_at", "last_event_at", "ended_at"}


class PostgresSessionStore:
    """Same contract on the TDD §7 tables. Needs an autocommit connection."""

    def __init__(self, conn: psycopg.Connection[tuple[object, ...]]) -> None:
        self.conn = conn

    def reserve_start(self, row: SessionRow, day: date) -> bool:
        with self.conn.transaction():
            inserted = self.conn.execute(
                "INSERT INTO sessions (id, ip_hash, level, status, created_at) "
                "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING RETURNING id",
                (row.id, row.ip_hash, row.level, row.status, row.created_at),
            ).fetchone()
            if inserted is None:
                return False
            self.count_start(row.ip_hash, day)
            return True

    def _rows(self, sql: str, args: tuple[Any, ...]) -> list[SessionRow]:
        with self.conn.cursor(row_factory=dict_row) as cur:
            return [SessionRow(**{**r, "id": str(r["id"])}) for r in cur.execute(sql, args)]

    def create(self, row: SessionRow) -> None:
        self.conn.execute(
            f"INSERT INTO sessions ({COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (row.id, row.ip_hash, row.level, row.status, row.created_at, row.error_code,
             row.warning, row.started_at, row.last_event_at, row.ended_at),
        )  # fmt: skip

    def get(self, session_id: str) -> SessionRow | None:
        rows = self._rows(f"SELECT {COLUMNS} FROM sessions WHERE id = %s", (session_id,))
        return rows[0] if rows else None

    def update(self, session_id: str, **fields: Any) -> None:
        bad = set(fields) - EDITABLE
        if bad:
            raise ValueError(f"not editable: {bad}")
        sets = ", ".join(f"{k} = %s" for k in fields)  # keys are from the allow-list above
        self.conn.execute(
            f"UPDATE sessions SET {sets} WHERE id = %s".encode(), (*fields.values(), session_id)
        )

    def delete(self, session_id: str) -> None:
        self.conn.execute("DELETE FROM sessions WHERE id = %s", (session_id,))

    def active_for_ip(self, ip_hash: str) -> list[SessionRow]:
        return self._rows(
            f"SELECT {COLUMNS} FROM sessions WHERE ip_hash = %s AND status = ANY(%s)",
            (ip_hash, list(ACTIVE)),
        )

    def all_sessions(self) -> list[SessionRow]:
        return self._rows(f"SELECT {COLUMNS} FROM sessions", ())

    def started_today(self, ip_hash: str, day: date) -> int:
        row = self.conn.execute(
            "SELECT sessions_started FROM ip_daily WHERE ip_hash = %s AND day = %s", (ip_hash, day)
        ).fetchone()
        return int(row[0]) if row else 0  # type: ignore[call-overload]

    def count_start(self, ip_hash: str, day: date) -> None:
        self.conn.execute(
            "INSERT INTO ip_daily (ip_hash, day, sessions_started) VALUES (%s, %s, 1) "
            "ON CONFLICT (ip_hash, day) DO UPDATE SET sessions_started = ip_daily.sessions_started + 1",
            (ip_hash, day),
        )

    def save_report(self, row: ReportRow) -> None:
        self.conn.execute(
            "INSERT INTO reports (session_id, report_json, created_at, expires_at) "
            "VALUES (%s, %s, %s, %s) ON CONFLICT (session_id) DO UPDATE SET report_json = EXCLUDED.report_json",
            (row.session_id, json.dumps(row.report), row.created_at, row.expires_at),
        )

    def get_report(self, session_id: str) -> ReportRow | None:
        with self.conn.cursor(row_factory=dict_row) as cur:
            r = cur.execute(
                "SELECT session_id, report_json, created_at, expires_at FROM reports WHERE session_id = %s",
                (session_id,),
            ).fetchone()
        if r is None:
            return None
        return ReportRow(str(r["session_id"]), r["report_json"], r["created_at"], r["expires_at"])

    def expired_reports(self, now: datetime) -> list[str]:
        rows = self.conn.execute("SELECT session_id FROM reports WHERE expires_at < %s", (now,))
        return [str(r[0]) for r in rows.fetchall()]

    def drop_ip_days_before(self, day: date) -> None:
        self.conn.execute("DELETE FROM ip_daily WHERE day < %s", (day,))
