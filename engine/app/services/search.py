"""A user's product check: look the product up, match suppliers, analyse the top results."""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select, update

from ..clock import utc_today
from ..config import settings
from ..db import SessionLocal
from ..engine import analyze
from ..fetch import BlockedError
from ..listing import Listing
from ..models import SearchJob, Usage, User, Workspace
from ..sources import amazon, demo
from .sourcing import suppliers_for, to_row

logger = logging.getLogger(__name__)

RESULTS_PER_SEARCH = 6


async def _find(query: str) -> list[tuple[Listing, str]]:
    if settings.demo:
        return demo.search(query)
    return [(listing, "default") for listing in await amazon.search(query, RESULTS_PER_SEARCH)]


async def run_search(job_id: str) -> None:
    with SessionLocal() as db:
        job = db.get(SearchJob, job_id)
        user = db.get(User, job.user_id) if job else None
        if not user:
            return   # the account was deleted while the job was queued
        brief = db.scalar(select(Workspace.brief).where(Workspace.owner_id == user.id, Workspace.is_default)) or {}

        def progress(text: str) -> None:
            job.progress = text
            db.commit()

        job.status = "running"
        progress("Searching marketplaces")
        try:
            found = (await _find(job.query))[:RESULTS_PER_SEARCH]
            done = 0

            async def check(sell: Listing, category: str) -> dict:
                nonlocal done
                suppliers = await suppliers_for(sell, category, job.mode)
                result = await analyze.opportunity(
                    sell, suppliers, category, user.settings, job.mode, brief.get("market", "US"),
                    brief.get("sourcing", "china"), brief.get("channel", "shopify"), demo=settings.demo)
                done += 1
                progress(f"Checked supplier costs for {done} of {len(found)}")
                return result

            results = await asyncio.gather(*(check(sell, category) for sell, category in found))
            rows = [to_row(o, "search", utc_today()) for o in results]
            db.add_all(rows)
            db.flush()
            job.result_ids = [row.id for row in rows]
            job.status, job.progress = "done", f"{len(rows)} products analysed"
        except Exception as e:
            logger.exception("Search %s failed", job_id)
            db.rollback()
            job.status, job.progress = "failed", "Search failed"
            job.error = ("The marketplace is refusing requests right now. Try again in a few minutes."
                         if isinstance(e, BlockedError) else "Something went wrong on our side. Try again.")
            # A failed check doesn't count against the daily allowance.
            db.execute(update(Usage).where(Usage.user_id == user.id, Usage.day == job.created_at.date(), Usage.searches > 0)
                       .values(searches=Usage.searches - 1))
        db.commit()
