"""Expiry, partial reports and retention (TDD §7, FR-43, FR-45, FR-52). Clock-injected."""

import logging
from datetime import timedelta

from api.services import Services, current_session
from api.store import ACTIVE, SessionRow
from intvia.engine import SessionNotFound

log = logging.getLogger("api.cleanup")


def refresh(svc: Services, row: SessionRow) -> SessionRow:
    """Apply the 10-minute rule to one session: partial report (>= 5 scored) or expire."""
    window = timedelta(seconds=svc.cfg.session.resume_window_s)
    if row.status not in ACTIVE or svc.clock() - row.last_activity <= window:
        return row
    scored = 0
    if row.status == "in_progress":
        try:
            scored = svc.engine.status(row.id).scored_answers
        except SessionNotFound:
            scored = 0
    if scored >= svc.cfg.session.partial_report_min_scored:  # C9
        svc.store.update(row.id, status="reporting")
        token = current_session.set(row.id)
        try:
            svc.engine.end_early(row.id)  # WRAP -> close -> report; on_report marks it done
        finally:
            current_session.reset(token)
    else:
        svc.store.update(
            row.id, status="failed", error_code="session_expired", ended_at=svc.clock()
        )
        svc.engine.delete(row.id)  # purge checkpoints and turn audio
    log.info("lifecycle", extra={"session_id": row.id, "from_status": row.status})
    updated = svc.store.get(row.id)
    assert updated is not None
    return updated


def run_cleanup(svc: Services) -> dict[str, int]:
    """The hourly job: expire, drop old failed sessions and old reports, prune counters."""
    now = svc.clock()
    expired = 0
    for row in svc.store.all_sessions():
        after = refresh(svc, row)
        expired += after.status != row.status
        if after.status == "failed" and now - (after.ended_at or after.created_at) > timedelta(
            hours=1
        ):
            svc.store.delete(after.id)
    old = svc.store.expired_reports(now)
    for session_id in old:
        svc.store.delete(session_id)
    svc.store.drop_ip_days_before(now.date())
    svc.quota.prune(now.date() - timedelta(days=7))
    log.info("cleanup", extra={"sessions_expired": expired, "reports_deleted": len(old)})
    return {"sessions_expired": expired, "reports_deleted": len(old)}
