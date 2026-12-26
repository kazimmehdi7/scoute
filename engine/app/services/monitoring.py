"""
Daily price checks for the watchlist and the Margin Sentinel.

Both keep an `inputs` dict: the numbers profit is calculated from, plus a "tracking" entry saying which of
them follow the market. A number the user typed in themselves is theirs and is never overwritten.
"""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Iterable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..clock import utc_today, utcnow
from ..config import settings
from ..db import SessionLocal
from ..engine import analyze, duty, sentinel
from ..fetch import FETCH_POOL_SIZE
from ..models import Alert, SentinelProduct, User, WatchItem, Workspace
from ..notify import send_alert_email
from ..sources import aliexpress, amazon, demo

logger = logging.getLogger(__name__)

HISTORY_DAYS = 60
MONITOR_CONFIDENCE = 0.8   # a product the user chose to track counts as a verified match
ALERT_TITLES = {"destroyed": "Opportunity destroyed", "weakened": "Opportunity weakened",
                "improved": "Opportunity improved", "tariff": "Import duty changed"}


def tracked_inputs(data: dict, inputs: dict) -> dict:
    """`inputs` plus what to keep refreshing. `data` is the product before the user's own edits."""
    base, supplier = data.get("inputs") or {}, data.get("supplier") or {}

    def untouched(key: str) -> bool:
        return key in base and base[key] == inputs[key]

    tracking = {
        "sell": inputs["sell"] == data["sell"].get("price"), "sell_base": inputs["sell"], "supplier_base": inputs["supplier"],
        "supplier_url": supplier.get("url") if untouched("supplier") else None,
        # Pack-size scaling and warehouse premium between the listing's price and the cost we use
        "supplier_factor": inputs["supplier"] / supplier["price"] if supplier.get("price") else 1.0,
        "duty": {"market": data.get("market", "US"), "sourcing": data.get("sourcing", "china")}
                if untouched("duty_rate") and data.get("mode") == "dropship" else None,
    }
    return {**inputs, "tracking": tracking}


@dataclass
class Market:
    """Freshly fetched prices, shared by everyone tracking the same product."""
    sell: dict[str, float | None]
    supplier: dict[str, float | None]


def _is_demo(item: WatchItem | SentinelProduct) -> bool:
    return settings.demo or item.asin.startswith("DEMO")


async def _fetch_market(items: Iterable[WatchItem | SentinelProduct]) -> Market:
    titles: dict[str, str] = {}
    urls: set[str] = set()
    for item in items:
        tracking = item.inputs.get("tracking") or {}
        if _is_demo(item):
            continue
        if tracking.get("sell") and item.asin and not item.asin.startswith("NOASIN"):
            titles[item.asin] = item.title
        if "aliexpress" in (tracking.get("supplier_url") or ""):
            urls.add(tracking["supplier_url"])
    slots = asyncio.Semaphore(FETCH_POOL_SIZE)

    async def sell_price(asin: str) -> float | None:
        result = await amazon.current_price(asin, titles[asin])
        return result.price if result.usable else None

    async def attempt(key: str, fetch: Awaitable[float | None]) -> tuple[str, float | None]:
        async with slots:
            try:
                return key, await fetch
            except Exception as e:
                logger.warning("Price check failed for %s: %s", key, e.__class__.__name__)
                return key, None

    sells = await asyncio.gather(*(attempt(asin, sell_price(asin)) for asin in titles))
    supplies = await asyncio.gather(*(attempt(url, aliexpress.item_price(url)) for url in urls))
    return Market(dict(sells), dict(supplies))


def _refresh(item: WatchItem | SentinelProduct, market: Market) -> dict:
    """The item's inputs at today's prices and duty. Anything we couldn't read keeps its last known value."""
    inputs = dict(item.inputs)
    tracking = inputs.get("tracking") or {}
    supplier_url = tracking.get("supplier_url")
    if _is_demo(item):
        sell, supplier = demo.drift(item.asin, tracking.get("sell_base", inputs["sell"]),
                                    tracking.get("supplier_base", inputs["supplier"]), utc_today())
        inputs["sell"] = sell if tracking.get("sell") else inputs["sell"]
        inputs["supplier"] = supplier if supplier_url else inputs["supplier"]
    else:
        if tracking.get("sell") and market.sell.get(item.asin):
            inputs["sell"] = market.sell[item.asin]
        if supplier_url and market.supplier.get(supplier_url):
            inputs["supplier"] = round(market.supplier[supplier_url] * tracking.get("supplier_factor", 1.0), 2)
    if tracking.get("duty"):
        estimate = duty.estimate(item.title, **tracking["duty"])
        inputs["duty_rate"], inputs["flat_duty"] = estimate["rate"], estimate["flat_usd"]
    return inputs


def summarize(inputs: dict) -> dict:
    result = analyze.evaluate(inputs, MONITOR_CONFIDENCE, MONITOR_CONFIDENCE)
    profit = result["profit"]
    return {"net": profit["net"], "margin": profit["margin"], "action": result["verdict"]["action"],
            "safety": result["failure"]["safety"], "sell": inputs["sell"], "supplier": inputs["supplier"],
            "max_buy_price": profit["max_buy_price"]}


def _alert_kind(before: dict, after: dict) -> str | None:
    old, new = before.get("net", 0), after["net"]
    if old > 0 and new <= 0:
        return "destroyed"
    if old > 0 and new < old * 0.75:
        return "weakened"
    if new > 0 and new > max(old, 0.01) * 1.25:
        return "improved"
    return None


def _with_day(history: list | None, entry: dict, day: date | None) -> list:
    """One history point per day, however often prices are checked."""
    today = (day or utc_today()).isoformat()
    return [h for h in history or [] if h.get("date") != today][-(HISTORY_DAYS - 1):] + [{"date": today, **entry}]


def _alert_recipients(db: Session) -> dict[str, str]:
    """workspace id -> owner's email, for owners who want alerts and proved the address is theirs."""
    rows = db.execute(select(Workspace.id, User.email, User.settings).join(User, User.id == Workspace.owner_id)
                      .where(User.email_verified))
    return {ws_id: email for ws_id, email, prefs in rows if (prefs or {}).get("alert_email", True)}


async def _run(model, workspace_id: str | None, update_item, page: str) -> int:
    """Refresh every tracked item, save each one, then send the emails for whatever changed."""
    query = select(model)
    if workspace_id:
        query = query.where(model.workspace_id == workspace_id)
    with SessionLocal() as db:
        items = db.scalars(query).all()
    market = await _fetch_market(items)   # can take minutes, so no database session is held open
    with SessionLocal() as db:
        items = db.scalars(query).all()   # read again: users may have changed or removed items meanwhile
        alerts = [alert for item in items if (alert := update_item(item, _refresh(item, market)))]
        db.add_all(alerts)
        recipients = _alert_recipients(db) if alerts else {}
        db.commit()
        emails = [(recipients[a.workspace_id], a.title, a.body) for a in alerts if a.workspace_id in recipients]
    for to, title, body in emails:
        await send_alert_email(to, title, body, page)
    logger.info("%s: %d checked, %d alerts", page, len(items), len(alerts))
    return len(alerts)


def update_watch(w: WatchItem, inputs: dict, day: date | None = None) -> Alert | None:
    """Recalculate one watched product. Returns an alert when its profit moved enough to matter."""
    before, after = w.last_result or {}, summarize(inputs)
    # Compare with the numbers last alerted on, so a slow slide still adds up to an alert.
    reference = before.get("reference") or before
    duty_changed = any(inputs.get(k) != w.inputs.get(k) for k in ("duty_rate", "flat_duty"))
    kind = "tariff" if duty_changed else _alert_kind(reference, after)
    alert = None
    if kind:
        alert = Alert(workspace_id=w.workspace_id, watch_id=w.id, kind=kind, title=f"{ALERT_TITLES[kind]}: {w.title[:60]}",
                      body=f"Profit per sale ${reference.get('net', 0):.2f} → ${after['net']:.2f}. "
                           f"Selling price ${reference.get('sell', 0):.2f} → ${after['sell']:.2f}, "
                           f"supplier ${reference.get('supplier', 0):.2f} → ${after['supplier']:.2f}"
                           + (f", duty rate {w.inputs['duty_rate']:.1%} → {inputs['duty_rate']:.1%}" if duty_changed else "")
                           + f". Now: {after['action'].replace('_', ' ').title()}.")
        reference = after
    w.inputs = inputs
    w.last_result = {**after, "reference": {k: reference.get(k, 0) for k in ("net", "sell", "supplier")}}
    w.history = _with_day(w.history, {"net": after["net"], "action": after["action"]}, day)
    w.last_checked = utcnow()
    return alert


def update_sentinel(sp: SentinelProduct, inputs: dict, day: date | None = None) -> Alert | None:
    """Recalculate one Sentinel product. Returns an alert when it got worse."""
    severity = {"THRIVING": 0, "STABLE": 0, "WARNING": 1, "CRITICAL": 2}
    health = sentinel.health(inputs, sp.reported_cpa)
    level, previous = health["threat_level"], sp.threat_level
    sp.inputs, sp.threat_level, sp.last_scanned_at = inputs, level, utcnow()
    sp.history = _with_day(sp.history, {"net": health["net_profit"], "threat": level}, day)
    if severity[level] <= severity.get(previous, 0):
        return None
    return Alert(workspace_id=sp.workspace_id, watch_id=sp.id, kind="destroyed" if level == "CRITICAL" else "weakened",
                 title=f"Sentinel {level.lower()}: {sp.title[:60]}",
                 body=f"{health['reasons'][0]} You can afford ${health['max_cpa']:.2f} per sale for ads; "
                      f"{'you pay' if health['cpa_reported'] else 'your plan is'} ${health['cpa']:.2f}.")


async def recalc_watch(workspace_id: str | None = None) -> int:
    return await _run(WatchItem, workspace_id, update_watch, "watchlist")


async def recalc_sentinel(workspace_id: str | None = None) -> int:
    return await _run(SentinelProduct, workspace_id, update_sentinel, "sentinel")
