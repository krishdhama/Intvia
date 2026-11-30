"""Client IP, hashing and per-IP limits (TDD §8, FR-48). Raw IPs are never stored or logged."""

import hashlib
from datetime import date

from fastapi import Request

from api.errors import ApiError
from api.store import SessionStore
from intvia.config.models import QuotaCfg


def client_ip(request: Request) -> str:
    """[ASSUMPTION] Render's proxy puts the client first in X-Forwarded-For (verify in M6)."""
    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()
    return first or (request.client.host if request.client else "unknown")


def ip_hash(ip: str, salt: str, day: date) -> str:
    """sha256(salt || ip || utc_day): changes daily, so hashes can't be linked across days."""
    return hashlib.sha256(f"{salt}|{ip}|{day.isoformat()}".encode()).hexdigest()


def check_ip(store: SessionStore, hashed: str, day: date, cfg: QuotaCfg) -> None:
    """One active session per IP (409) and `per_ip_daily` starts per UTC day (429)."""
    if len(store.active_for_ip(hashed)) >= cfg.per_ip_active:
        raise ApiError("active_session_exists")
    if store.started_today(hashed, day) >= cfg.per_ip_daily:
        raise ApiError("ip_daily_limit")
