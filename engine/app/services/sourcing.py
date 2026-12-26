"""Shared steps for the feed and search: find suppliers, save an analysed product, show it to a user."""
from __future__ import annotations

import logging
from datetime import date

from ..config import settings
from ..engine import analyze
from ..listing import Listing
from ..models import Opportunity
from ..sources import aliexpress, demo, ebay

logger = logging.getLogger(__name__)


async def suppliers_for(sell: Listing, category: str, mode: str) -> list[Listing]:
    if mode == "affiliate":
        return []
    if settings.demo:
        return demo.suppliers(sell, category)
    query = aliexpress.cost_query(sell.title)
    try:
        if mode == "resell":
            return await ebay.search(query, 6) if ebay.enabled() else []
        return await aliexpress.search(query, 6)
    except Exception as e:
        logger.warning("Supplier lookup failed for %r: %s: %s", query, e.__class__.__name__, e)
        return []


def to_row(o: dict, origin: str, day: date) -> Opportunity:
    profit, failure, sell = o["profit"] or {}, o["failure"] or {}, o["sell"]
    return Opportunity(origin=origin, category=o["category"], feed_date=day, mode=o["mode"], asin=sell["source_id"],
                       title=sell["title"][:500], image_url=(sell.get("image_url") or "")[:800], action=o["action"],
                       net_profit=profit.get("net", 0.0), margin=profit.get("margin", 0.0),
                       sell_price=sell.get("price") or 0.0, safety=failure.get("safety", "LOW"),
                       rank_score=analyze.rank_score(o), is_demo=o["is_demo"], data=o)


def personalize(data: dict, user_settings: dict, brief: dict) -> dict:
    """The same product with this user's costs, market, sales channel and sourcing."""
    if not data.get("cost_basis"):
        return data
    return {**data, **analyze.economics(data, user_settings or {}, brief.get("market", "US"),
                                        brief.get("sourcing", "china"), brief.get("channel", "shopify"))}
