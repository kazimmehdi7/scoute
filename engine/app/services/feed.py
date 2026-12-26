"""The daily list: find candidates per category, match suppliers, keep what still makes money."""
from __future__ import annotations

import asyncio
import logging

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from ..clock import utc_today, utcnow
from ..config import PLANS, settings
from ..db import SessionLocal
from ..engine import analyze
from ..engine.tables import load
from ..fetch import FETCH_POOL_SIZE
from ..listing import Listing
from ..models import FeedRun, Opportunity
from ..sources import amazon, demo, risk
from .sourcing import personalize, suppliers_for, to_row

logger = logging.getLogger(__name__)

SUPPLIER_LOOKUPS_PER_CATEGORY = 25
PUBLISHED_PER_CATEGORY = 20
WORTH_SHOWING = ("SOURCE", "SOURCE_SMALL", "WAIT")


async def _candidates(category: str, notes: dict) -> list[Listing]:
    if settings.demo:
        notes["source"] = "demo"
        return demo.candidates(category)
    source = load("categories")[category]
    found: list[Listing] = []
    try:
        found = await amazon.movers(source["movers"], 60)
        notes["movers"] = len(found)
    except Exception as e:
        notes["movers_error"] = f"{e.__class__.__name__}: {e}"
    if len(found) < 10:
        try:
            extra = await amazon.search(source["search"], 20)
            seen = {c.source_id for c in found}
            found += [c for c in extra if c.source_id not in seen]
            notes["search"] = len(extra)
        except Exception as e:
            notes["search_error"] = f"{e.__class__.__name__}: {e}"
    return found


def _worth_a_lookup(c: Listing) -> bool:
    """Cheap checks before spending a supplier lookup on a product."""
    return bool(c.price and 8 <= c.price <= 150 and (c.rating or 4.0) >= 3.8
                and "dropship" in risk.evaluate(c.title, c.brand)["modes"])


async def _analyse(candidates: list[Listing], category: str) -> list[dict]:
    shortlist = sorted(filter(_worth_a_lookup, candidates), key=lambda c: c.rank or 999)[:SUPPLIER_LOOKUPS_PER_CATEGORY]
    slots = asyncio.Semaphore(FETCH_POOL_SIZE)   # no point queueing more lookups than there are browsers

    async def one(sell: Listing) -> dict:
        async with slots:
            suppliers = await suppliers_for(sell, category, "dropship")
            return await analyze.opportunity(sell, suppliers, category, {}, demo=settings.demo)

    results = await asyncio.gather(*(one(sell) for sell in shortlist))
    good = [o for o in results if o["action"] in WORTH_SHOWING]
    return sorted(good, key=analyze.rank_score, reverse=True)[:PUBLISHED_PER_CATEGORY]


async def build_feed(category: str) -> FeedRun:
    today = utc_today()
    run = FeedRun(category=category, feed_date=today)
    notes: dict = {}
    with SessionLocal() as db:
        db.add(run)
        db.commit()
    published: list[dict] = []
    try:
        candidates = await _candidates(category, notes)
        run.candidates = len(candidates)
        published = await _analyse(candidates, category)
        run.status = "done"
    except Exception as e:
        logger.exception("Feed build failed for %s", category)
        run.status = "failed"
        notes["error"] = f"{e.__class__.__name__}: {e}"
    run.published, run.notes, run.finished_at = len(published), notes, utcnow()
    with SessionLocal() as db:
        if published:   # an empty run (e.g. a blocked source) keeps the previous list visible
            db.execute(delete(Opportunity).where(Opportunity.origin == "feed", Opportunity.category == category,
                                                 Opportunity.feed_date == today))
            db.add_all(to_row(o, "feed", today) for o in published)
        run = db.merge(run)
        db.commit()
    logger.info("Feed %s: %d candidates, %d published (%s)", category, run.candidates, run.published, run.status)
    return run


async def build_all_feeds() -> None:
    for category in settings.feed_categories:
        await build_feed(category)


def feed_for(db: Session, brief: dict, user_settings: dict) -> list[tuple[Opportunity, dict]]:
    """Each category's latest list with this user's numbers, filtered by their brief, best first."""
    wanted = brief.get("categories") or ["kitchen"]
    latest = db.execute(select(Opportunity.category, func.max(Opportunity.feed_date))
                        .where(Opportunity.origin == "feed", Opportunity.category.in_(wanted))
                        .group_by(Opportunity.category)).all()
    if not latest:
        return []
    rows = db.scalars(select(Opportunity).where(
        Opportunity.origin == "feed",
        or_(*(and_(Opportunity.category == category, Opportunity.feed_date == day) for category, day in latest)),
        Opportunity.sell_price.between(brief.get("price_min", 0), brief.get("price_max", 9999))))

    items = []
    for row in rows:
        data = personalize(row.data, user_settings, brief)
        profit = data["profit"]
        clears_brief = (data["action"] in ("SOURCE", "SOURCE_SMALL") and profit["margin"] >= brief.get("min_margin", 0)
                        and profit["net"] >= brief.get("min_profit", 0))
        if clears_brief or data["action"] == "WAIT":
            items.append((row, data))
    items.sort(key=lambda item: (-analyze.rank_score(item[1]), item[0].id))
    return items


def unlocked_ids(items: list[tuple[Opportunity, dict]], plan_name: str) -> set[str]:
    """Which products this plan may see in full."""
    return {row.id for row, _ in items[:PLANS[plan_name]["feed_items"]]}
