"""Housekeeping: close searches a restart interrupted and delete data nobody can reach any more."""
from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import delete, select, update

from ..clock import utc_today, utcnow
from ..db import SessionLocal
from ..models import AuthToken, FeedRun, Opportunity, SearchJob, SentinelProduct, WatchItem
from .guest import delete_expired_guests

logger = logging.getLogger(__name__)

STUCK_AFTER = timedelta(minutes=20)
KEEP_DAYS = 30


def cleanup() -> None:
    now, cutoff = utcnow(), utc_today() - timedelta(days=KEEP_DAYS)
    with SessionLocal() as db:
        db.execute(update(SearchJob).where(SearchJob.status.in_(("queued", "running")), SearchJob.created_at < now - STUCK_AFTER)
                   .values(status="failed", progress="Search failed", error="This search was interrupted. Try again."))
        removed = db.execute(delete(Opportunity).where(
            Opportunity.feed_date < cutoff,
            Opportunity.id.not_in(select(WatchItem.opportunity_id)),
            Opportunity.id.not_in(select(SentinelProduct.opportunity_id)))).rowcount
        db.execute(delete(SearchJob).where(SearchJob.created_at < now - timedelta(days=KEEP_DAYS)))
        db.execute(delete(FeedRun).where(FeedRun.feed_date < cutoff))
        db.execute(delete(AuthToken).where(AuthToken.expires_at < now))
        delete_expired_guests(db)
        db.commit()
    logger.info("Cleanup removed %d old opportunities", removed)
