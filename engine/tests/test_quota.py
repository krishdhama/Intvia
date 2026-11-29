"""Neuron arithmetic, the daily UTC reset and the start guard (TDD §8)."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from intvia.config.models import PolicyConfig
from intvia.providers.base import Usage
from intvia.quota import (
    InMemoryQuotaStore,
    QuotaError,
    QuotaMeter,
    guard,
    neurons,
    quota_day,
    remaining,
)


@pytest.mark.parametrize(
    ("usage", "expected"),
    [
        # 3,500 in + 350 out: 0.0035·4625 + 0.00035·30475 = 16.1875 + 10.66625 = 26.85375
        (Usage("llm", "analyze_answer", 3500, 350), 26.85375),
        (Usage("stt", "send", audio_s=60), 46.63),  # one audio minute
        (Usage("tts", "speak", audio_s=30), 9.315),  # half a minute x 18.63
    ],
)
def test_neurons(policy: PolicyConfig, usage: Usage, expected: float) -> None:
    assert neurons(usage, policy.quota.rates) == pytest.approx(expected)


IST = timezone(timedelta(hours=5, minutes=30))


@pytest.mark.parametrize(
    ("now", "hour", "day"),
    [
        (datetime(2026, 11, 28, 23, 59, tzinfo=UTC), 0, date(2026, 11, 28)),
        (datetime(2026, 11, 29, 0, 0, tzinfo=UTC), 0, date(2026, 11, 29)),
        (datetime(2026, 11, 29, 5, 29, tzinfo=IST), 0, date(2026, 11, 28)),  # 23:59 UTC
        (datetime(2026, 11, 29, 5, 30, tzinfo=IST), 0, date(2026, 11, 29)),  # reset at 05:30 IST
        (datetime(2026, 11, 29, 2, 0, tzinfo=UTC), 3, date(2026, 11, 28)),
    ],
)
def test_quota_day_resets_at_utc_hour(now: datetime, hour: int, day: date) -> None:
    assert quota_day(now, hour) == day


def test_remaining_reserves_for_active_sessions(policy: PolicyConfig) -> None:
    # 10,000 - 3,000 used - reserve (2,500 - 1,000) - (2,500 - 3,000 -> 0) = 5,500
    assert remaining(3000, [1000, 3000], policy.quota) == 5500
    assert remaining(0, [], policy.quota) == 10000


def test_guard(policy: PolicyConfig) -> None:
    guard(2500, policy.quota)  # exactly enough
    with pytest.raises(QuotaError, match="2499 left") as err:
        guard(2499.4, policy.quota)
    assert err.value.remaining == 2499.4


def test_meter_records_per_day_and_session(policy: PolicyConfig) -> None:
    store = InMemoryQuotaStore()
    clock = iter(
        [datetime(2026, 11, 28, 23, 0, tzinfo=UTC), datetime(2026, 11, 29, 1, 0, tzinfo=UTC)]
    )
    meter = QuotaMeter(store, policy.quota, "s1", clock=lambda: next(clock))
    meter(Usage("stt", "send", audio_s=60))
    meter(Usage("tts", "speak", audio_s=60))
    assert store.used(date(2026, 11, 28)) == pytest.approx(46.63)
    assert store.used(date(2026, 11, 29)) == pytest.approx(18.63)
    assert store.session_used("s1") == pytest.approx(65.26)
    assert store.session_used("other") == 0 and store.used(date(2026, 1, 1)) == 0
    QuotaMeter(store, policy.quota)(Usage("llm", "parse_inputs", 1000, 0))  # no session
    assert len(store.events) == 3 and store.events[-1][1] is None


def test_migration_files_are_idempotent_ddl() -> None:
    from intvia.db import migration_sql

    (sql,) = migration_sql()
    creates = [ln for ln in sql.splitlines() if ln.startswith("CREATE")]
    assert len(creates) == 7 and all("IF NOT EXISTS" in ln for ln in creates)
    for table in ("sessions", "reports", "turn_audio", "quota_daily", "quota_events", "ip_daily"):
        assert f"CREATE TABLE IF NOT EXISTS {table} (" in sql


def test_prune_keeps_the_last_seven_days(policy: PolicyConfig) -> None:
    store = InMemoryQuotaStore()
    for day in (date(2026, 11, 1), date(2026, 11, 20)):
        store.add(day, "s", Usage("stt", "send", audio_s=60), 46.63)
    store.prune(date(2026, 11, 13))
    assert store.used(date(2026, 11, 1)) == 0 and store.used(date(2026, 11, 20)) > 0
    assert [e[0] for e in store.events] == [date(2026, 11, 20)]
