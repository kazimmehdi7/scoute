"""How stored rows are shown to the frontend."""
from __future__ import annotations

from ..engine import sentinel
from ..models import Opportunity, SentinelProduct, WatchItem


def _break_point(data: dict, key: str) -> float | None:
    return next((p["break_point"] for p in (data["failure"] or {}).get("points", []) if p["key"] == key), None)


def card(row: Opportunity, data: dict, full: bool) -> dict:
    """One line in a product table. `full` includes the numbers paid plans get."""
    profit, supplier = data["profit"] or {}, data.get("supplier") or {}
    out = {"id": row.id, "title": row.title, "category": row.category, "image_url": row.image_url,
           "action": data["action"], "net": profit.get("net"), "margin": profit.get("margin"),
           "sell": row.sell_price or None, "safety": (data["failure"] or {}).get("safety"),
           "why_today": data.get("why_today"), "is_demo": row.is_demo, "feed_date": row.feed_date.isoformat(),
           "supplier_price": supplier.get("price"), "supplier_ship": supplier.get("shipping_cost"),
           "duty": profit.get("duty"), "costs": round(sum(profit.get(k, 0) for k in ("fees", "ads", "returns", "buffer")), 2),
           "commission": data["affiliate"]["per_sale"] if data["mode"] == "affiliate" else None, "locked": not full}
    if full:
        out.update(max_buy_price=profit.get("max_buy_price"), max_ad_per_sale=profit.get("max_ad_per_sale"),
                   break_sell=_break_point(data, "sell"), break_supplier=_break_point(data, "supplier"))
    return out


def detail(row: Opportunity, data: dict, full: bool) -> dict:
    out = {**data, "id": row.id, "origin": row.origin, "locked": not full}
    if not full and data["profit"]:
        out.update(failure=None, profit_alt=None, launch=None, inputs=None, cost_basis=None,
                   profit={k: data["profit"][k] for k in ("net", "margin", "sell", "target")})
    return out


def watch_out(w: WatchItem) -> dict:
    return {"id": w.id, "opportunity_id": w.opportunity_id, "title": w.title, "last": w.last_result,
            "history": w.history, "last_checked": w.last_checked.isoformat() if w.last_checked else None}


def sentinel_out(sp: SentinelProduct) -> dict:
    return {"id": sp.id, "opportunity_id": sp.opportunity_id, "title": sp.title, "sku": sp.sku,
            "sell": sp.inputs["sell"], "supplier": sp.inputs["supplier"], "reported_cpa": sp.reported_cpa,
            "health": sentinel.health(sp.inputs, sp.reported_cpa), "history": sp.history,
            "last_scanned_at": sp.last_scanned_at.isoformat()}
