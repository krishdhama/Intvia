"""Everything a request needs, built once: engine, stores, config, clock, salt, locks."""

import asyncio
import secrets
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from api.store import InMemorySessionStore, ReportRow, SessionStore
from intvia.config.loader import Settings, load_levels, load_policy
from intvia.config.models import LevelsConfig, PolicyConfig
from intvia.engine import InterviewEngine
from intvia.providers import Providers, build
from intvia.providers.base import Usage
from intvia.quota import InMemoryQuotaStore, QuotaMeter, QuotaStore, quota_day, remaining
from intvia.records import Report

Clock = Callable[[], datetime]
# The session a model call belongs to, set around every engine call (quota attribution).
current_session: ContextVar[str | None] = ContextVar("current_session", default=None)
DEFAULT_ORIGINS = ("http://localhost:5173", "https://intvia.pages.dev")  # Pages placeholder


@dataclass
class Services:
    cfg: PolicyConfig
    levels: LevelsConfig
    store: SessionStore
    quota: QuotaStore
    clock: Clock
    salt: str
    origins: list[str]
    engine: InterviewEngine = field(init=False)
    locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    max_answer_bytes: int = 0

    def __post_init__(self) -> None:
        self.max_answer_bytes = self.max_answer_bytes or self.cfg.uploads.max_answer_bytes

    def usage_sink(self, u: Usage) -> None:
        QuotaMeter(self.quota, self.cfg.quota, current_session.get(), self.clock)(u)

    def on_report(self, session_id: str, report: Report) -> None:
        """Persist before the engine purges resume text, audio and checkpoints (FR-42)."""
        now = self.clock()
        ttl = timedelta(seconds=self.cfg.session.report_ttl_s)
        row = ReportRow(session_id, report.model_dump(mode="json"), now, now + ttl)
        self.store.save_report(row)
        if self.store.get(session_id) is not None:
            self.store.update(session_id, status="done", ended_at=now)

    def quota_left(self) -> float:
        day = quota_day(self.clock(), self.cfg.quota.reset_utc_hour)
        active = [
            s
            for s in self.store.all_sessions()
            if s.status in ("preparing", "ready", "in_progress")
        ]
        used = [self.quota.session_used(s.id) for s in active]
        return remaining(self.quota.used(day), used, self.cfg.quota)

    def lock(self, session_id: str) -> asyncio.Lock:
        return self.locks.setdefault(session_id, asyncio.Lock())


def make_services(
    providers: Callable[[Callable[[Usage], None]], Providers],
    *,
    cfg: PolicyConfig | None = None,
    levels: LevelsConfig | None = None,
    store: SessionStore | None = None,
    quota: QuotaStore | None = None,
    clock: Clock = lambda: datetime.now(UTC),
    salt: str | None = None,
    origins: list[str] | None = None,
    engine_kw: dict[str, object] | None = None,
) -> Services:
    """`providers` receives the usage sink, so every model call is metered per session."""
    cfg = cfg or load_policy()
    levels = levels or load_levels()
    svc = Services(
        cfg=cfg,
        levels=levels,
        store=store or InMemorySessionStore(),
        quota=quota or InMemoryQuotaStore(),
        clock=clock,
        salt=salt or secrets.token_hex(16),  # no salt set: a random one per process
        origins=origins or list(DEFAULT_ORIGINS),
    )
    svc.engine = InterviewEngine(
        cfg, levels, providers(svc.usage_sink), clock=clock, on_report=svc.on_report,
        **(engine_kw or {}),  # type: ignore[arg-type]
    )  # fmt: skip
    return svc


def services_from_env(settings: Settings | None = None) -> Services:
    """Production wiring: Postgres when DATABASE_URL is set, else in-memory (local dev)."""
    settings = settings or Settings()
    cfg = load_policy()
    origins = [o.strip() for o in settings.allowed_origins.split(",") if o.strip()]
    kw: dict[str, object] = {}
    store: SessionStore | None = None
    quota: QuotaStore | None = None
    if settings.database_url:
        import psycopg

        from api.store import PostgresSessionStore
        from intvia.audio_store import AudioStore, PostgresAudioStore
        from intvia.db import migrate
        from intvia.graph.build import postgres_saver
        from intvia.neon_audio import NeonAudioStore
        from intvia.quota import PostgresQuotaStore

        # shortcut: one shared autocommit connection; move to a pool if requests queue on it.
        conn = psycopg.connect(settings.database_url, autocommit=True, prepare_threshold=0)
        direct = settings.database_url_unpooled or settings.database_url
        with psycopg.connect(direct, autocommit=True) as migration_conn:
            migrate(migration_conn)
        audio: AudioStore = PostgresAudioStore(conn)
        if settings.aws_endpoint_url_s3:
            audio = NeonAudioStore(settings, audio)
        store, quota = PostgresSessionStore(conn), PostgresQuotaStore(conn)
        kw = {
            "audio_store": audio,
            "checkpointer": postgres_saver(direct),
        }
    return make_services(
        lambda sink: build(settings, cfg, on_usage=sink),
        cfg=cfg,
        store=store,
        quota=quota,
        salt=settings.ip_hash_salt,
        origins=origins,
        engine_kw=kw,
    )
