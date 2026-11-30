"""Neuron accounting and the daily quota guard (TDD §8). Counters live in Postgres in prod."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Protocol

import psycopg

from intvia.config.models import QuotaCfg, QuotaRatesCfg
from intvia.providers.base import Usage


class QuotaError(RuntimeError):
    """Fewer than `min_to_start` neurons left today (HTTP 429 quota_exhausted)."""

    def __init__(self, remaining: float) -> None:
        super().__init__(f"daily neuron quota exhausted: {remaining:.0f} left")
        self.remaining = remaining


def neurons(u: Usage, rates: QuotaRatesCfg) -> float:
    """llm = in/1e6·4625 + out/1e6·30475; stt = min·46.63; tts = min·18.63."""
    if u.kind == "llm":
        return (
            u.in_tokens / 1e6 * rates.llm_input_per_m_tokens
            + u.out_tokens / 1e6 * rates.llm_output_per_m_tokens
        )
    per_min = rates.stt_per_audio_min if u.kind == "stt" else rates.tts_per_audio_min
    return u.audio_s / 60 * per_min


def quota_day(now: datetime, reset_utc_hour: int) -> date:
    """The quota day: resets at `reset_utc_hour` UTC (00:00 UTC = 05:30 IST)."""
    return (now.astimezone(UTC) - timedelta(hours=reset_utc_hour)).date()


def remaining(used_today: float, active_used: list[float], cfg: QuotaCfg) -> float:
    """daily - used - sum over active sessions of max(0, min_to_start - their use) (TDD §8)."""
    reserve = sum(max(0.0, cfg.min_to_start - used) for used in active_used)
    return cfg.daily_neurons - used_today - reserve


def guard(left: float, cfg: QuotaCfg) -> None:
    """A new session needs at least `min_to_start` neurons left."""
    if left < cfg.min_to_start:
        raise QuotaError(left)


class QuotaStore(Protocol):
    def add(self, day: date, session_id: str | None, u: Usage, cost: float) -> None: ...
    def used(self, day: date) -> float: ...
    def session_used(self, session_id: str) -> float: ...
    def prune(self, before: date) -> None: ...


class InMemoryQuotaStore:
    def __init__(self) -> None:
        self.daily: dict[date, float] = {}
        self.sessions: dict[str, float] = {}
        self.events: list[tuple[date, str | None, Usage, float]] = []

    def add(self, day: date, session_id: str | None, u: Usage, cost: float) -> None:
        self.daily[day] = self.daily.get(day, 0.0) + cost
        if session_id is not None:
            self.sessions[session_id] = self.sessions.get(session_id, 0.0) + cost
        self.events.append((day, session_id, u, cost))

    def used(self, day: date) -> float:
        return self.daily.get(day, 0.0)

    def session_used(self, session_id: str) -> float:
        return self.sessions.get(session_id, 0.0)

    def prune(self, before: date) -> None:
        """Drop daily totals and events older than `before` (TDD §7 cleanup: 7 days)."""
        self.daily = {d: v for d, v in self.daily.items() if d >= before}
        self.events = [e for e in self.events if e[0] >= before]


class PostgresQuotaStore:
    """quota_daily + quota_events + sessions.neurons_used (TDD §7). Needs an autocommit conn."""

    def __init__(self, conn: psycopg.Connection[tuple[object, ...]]) -> None:
        self.conn = conn

    def add(self, day: date, session_id: str | None, u: Usage, cost: float) -> None:
        units = u.in_tokens + u.out_tokens if u.kind == "llm" else u.audio_s
        with self.conn.transaction():
            self.conn.execute(
                "INSERT INTO quota_daily (day, neurons_used) VALUES (%s, %s) "
                "ON CONFLICT (day) DO UPDATE SET neurons_used = quota_daily.neurons_used + %s",
                (day, cost, cost),
            )
            self.conn.execute(
                "INSERT INTO quota_events (day, session_id, kind, node, units, neurons) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (day, session_id, u.kind, u.node, units, cost),
            )
            if session_id is not None:
                self.conn.execute(
                    "UPDATE sessions SET neurons_used = neurons_used + %s WHERE id = %s",
                    (cost, session_id),
                )

    def used(self, day: date) -> float:
        row = self.conn.execute("SELECT neurons_used FROM quota_daily WHERE day = %s", (day,))
        found = row.fetchone()
        return float(found[0]) if found else 0.0  # type: ignore[arg-type]

    def session_used(self, session_id: str) -> float:
        row = self.conn.execute("SELECT neurons_used FROM sessions WHERE id = %s", (session_id,))
        found = row.fetchone()
        return float(found[0]) if found else 0.0  # type: ignore[arg-type]

    def prune(self, before: date) -> None:
        with self.conn.transaction():
            self.conn.execute("DELETE FROM quota_daily WHERE day < %s", (before,))
            self.conn.execute("DELETE FROM quota_events WHERE day < %s", (before,))


class QuotaMeter:
    """A UsageSink that prices each call and records it for one session."""

    def __init__(
        self,
        store: QuotaStore,
        cfg: QuotaCfg,
        session_id: str | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.store = store
        self.cfg = cfg
        self.session_id = session_id
        self.clock = clock

    def __call__(self, u: Usage) -> None:
        day = quota_day(self.clock(), self.cfg.reset_utc_hour)
        self.store.add(day, self.session_id, u, neurons(u, self.cfg.rates))
