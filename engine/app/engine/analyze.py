"""
Turn one marketplace listing + supplier candidates into a full opportunity:
True Profit (+ the alternative sourcing scenario), Failure Map, verdict, evidence.
"""
from __future__ import annotations

import time

from ..listing import Listing
from ..sources import risk
from . import duty, failure, launch, matching, profit, verdict
from .entity import extract_pack_qty
from .tables import load

DEFAULTS = {"ad_cost_pct": 0.20, "target_profit_pct": 0.15, "buffer_pct": 0.05, "us_warehouse_premium": 0.30}
RESELL_OUTBOUND_SHIP = 5.00   # estimate: you ship the item on to your buyer
MIN_MATCH = 0.5               # below this the supplier is probably a different product -> "Add supplier"
DEFAULT_SHIP = 4.00           # used only when the supplier listing shows no shipping cost — always disclosed


def build_inputs(sell_price: float, supplier_price: float, ship: float, category: str, title: str,
                 user: dict, channel: str, market: str, sourcing: str, mode: str) -> tuple[dict, dict]:
    """The numbers profit is calculated from, and the duty estimate behind them."""
    u = {**DEFAULTS, **(user or {})}
    resell = mode == "resell"
    duty_info = duty.estimate(title, market, "domestic" if resell else sourcing)
    broker, supplier = 0.0, supplier_price
    if resell:
        ship += RESELL_OUTBOUND_SHIP
    elif sourcing == "us_warehouse":
        supplier = round(supplier_price * (1 + u["us_warehouse_premium"]), 2)
    elif sourcing == "china" and market == "US":
        broker = load("duty_rates")["china_postal_fee_estimate_usd"]
    return_rates = load("return_rates")
    inputs = {"sell": sell_price, "supplier": supplier, "ship": ship, "duty_rate": duty_info["rate"],
              "flat_duty": duty_info["flat_usd"], "broker": broker, "channel": channel,
              "ad_pct": 0.0 if resell else u["ad_cost_pct"],
              "return_rate": return_rates.get(category, return_rates["default"]),
              "buffer_pct": u["buffer_pct"], "target_pct": u["target_profit_pct"]}
    return inputs, duty_info


def evaluate(inputs: dict, confidence: float, match: float, rank=None, rank_before=None, blocked: bool = False) -> dict:
    p = profit.compute(inputs)
    f = failure.analyse(inputs)
    return {"profit": p, "failure": f, "verdict": verdict.decide(p, f, confidence, match, rank, rank_before, blocked)}


def economics(opp: dict, user: dict, market: str, sourcing: str, channel: str) -> dict:
    """Every number that depends on who is asking: their costs, market, channel and sourcing.

    `opp` supplies the facts (selling price, comparable supplier cost, ranks). Used when an opportunity
    is first analysed and again whenever it is shown to a user with different settings.
    """
    sell, cost, mode = opp["sell"], opp["cost_basis"], opp["mode"]

    def scenario(source: str) -> tuple[dict, dict, dict]:
        inputs, duty_info = build_inputs(sell["price"], cost["supplier"], cost["ship"], opp["category"],
                                         sell["title"], user, channel, market, source, mode)
        return inputs, duty_info, evaluate(inputs, opp["confidence"], opp["match_confidence"],
                                           sell.get("rank"), sell.get("rank_before"))

    inputs, duty_info, result = scenario(sourcing)
    alternative = None
    if mode == "dropship" and market == "US":
        other = "us_warehouse" if sourcing == "china" else "china"
        alternative = {"sourcing": other, **scenario(other)[2]["profit"]}
    if not cost["ship_known"]:
        next(line for line in result["profit"]["lines"] if line["key"] == "ship")["label"] = "Shipping to customer (estimate)"
    return {"action": result["verdict"]["action"], "inputs": inputs, "duty": duty_info, "profit": result["profit"],
            "profit_alt": alternative, "failure": result["failure"], "verdict": result["verdict"],
            "market": market, "sourcing": sourcing, "channel": channel}


def why_today(sell: Listing) -> str:
    if sell.rank and sell.rank_before and sell.rank_before > sell.rank:
        return f"Sales rank {sell.rank_before} → {sell.rank} in the last 24 hours"
    if sell.rank:
        return f"#{sell.rank} in its category right now"
    if sell.review_count:
        return f"{sell.review_count:,} reviews — proven demand"
    return "Found in your search"


def _cost_basis(sell: Listing, sup: Listing) -> tuple[dict, list[str]]:
    """Supplier cost for the same quantity the marketplace listing sells, with every assumption spelled out."""
    assumptions: list[str] = []
    sell_qty = extract_pack_qty(sell.title)
    sup_qty = int(sup.raw.get("pack_qty") or extract_pack_qty(sup.title)) or 1
    factor = sell_qty / sup_qty
    supplier_cost = round(sup.price * factor, 2)
    if factor != 1:
        assumptions.append(f"The marketplace listing is {sell_qty} units and the supplier listing is {sup_qty}, "
                           f"so supplier cost is ${sup.price:.2f} × {factor:g} = ${supplier_cost:.2f}.")
    if str(sup.raw.get("cost_basis", "")).startswith("original"):
        why = "new shoppers" if sup.raw.get("new_shopper_price") else "bundle purchases"
        assumptions.append(f"The supplier shows ${sup.raw.get('shown_price'):.2f}, but only for {why}. "
                           f"Repeat orders pay the regular ${sup.price:.2f}, which is what we use.")
    ship_known = sup.shipping_cost is not None
    if not ship_known:
        over = sup.raw.get("free_shipping_over")
        assumptions.append(f"Shipping isn't shown on the supplier listing, so we use a ${DEFAULT_SHIP:.2f} estimate"
                           + (f" (it's free only on orders over ${over:.2f})" if over else "")
                           + ". Check it on the supplier page and enter the real figure.")
    return {"supplier": supplier_cost, "ship": sup.shipping_cost if ship_known else DEFAULT_SHIP,
            "ship_known": ship_known, "factor": factor}, assumptions


def _affiliate_verdict(sell: Listing, commission: dict) -> dict:
    if not sell.price:
        return {"action": verdict.NO_MATCH, "reasons": ["Selling price not available, so commission can't be estimated"]}
    reasons = [f"Earns about ${commission['per_sale']:.2f} per sale at {commission['rate']:.1%} commission (estimate)"]
    if verdict.momentum_up(sell.rank, sell.rank_before):
        reasons.append(f"Sales rank moved {sell.rank_before} → {sell.rank} in the last 24h")
    return {"action": verdict.AFFILIATE, "reasons": reasons}


async def opportunity(sell: Listing, suppliers: list[Listing], category: str, user_settings: dict,
                      mode: str = "dropship", market: str = "US", sourcing: str = "china", channel: str = "shopify",
                      demo: bool = False) -> dict:
    r = risk.evaluate(sell.title, sell.brand)
    sup, match = matching.best(sell, suppliers)
    alternatives = [s.to_dict() for s in sorted(suppliers, key=lambda s: s.price or 999)
                    if not sup or s.source_id != sup.source_id][:3]
    rates = load("affiliate_rates")
    rate = rates.get(category, rates["default"])
    commission = {"rate": rate, "per_sale": round((sell.price or 0) * rate, 2)}
    confidence = 0.4 + (0.15 if sell.price else 0) + (0.1 if sell.rating else 0) + (0.2 if sup and match >= 0.6 else 0)

    opp = {
        "sell": sell.to_dict(), "supplier": sup.to_dict() if sup else None, "supplier_alternatives": alternatives,
        "match_confidence": match, "category": category, "mode": mode, "market": market, "sourcing": sourcing,
        "channel": channel, "risk": r, "why_today": why_today(sell), "is_demo": demo, "generated_at": time.time(),
        "duty_version": duty.version(), "affiliate": commission, "assumptions": [], "cost_basis": None,
        "inputs": None, "duty": None, "profit": None, "profit_alt": None, "failure": None,
        "launch": launch.build(sell.title, {}), "evidence": _evidence(sell, sup, demo),
    }

    def without_profit(outcome: dict, max_confidence: float) -> dict:
        return {**opp, "action": outcome["action"], "verdict": outcome, "confidence": round(min(confidence, max_confidence), 2)}

    # Brand/IP risk decides first: no supplier or price can make a blocked product sellable.
    if mode not in r["modes"]:
        return without_profit({"action": verdict.SKIP, "reasons": [r["reason"] or "Brand risk"]}, 0.9)
    if mode == "affiliate":
        return without_profit(_affiliate_verdict(sell, commission), 0.9)
    if not sell.price or not sup or match < MIN_MATCH:
        if sell.price:
            reason = "No reliable supplier match yet"
        elif sell.raw.get("price_status") == "unverified":
            reason = "Selling price couldn't be verified on the page, so it isn't used"
        else:
            reason = "Selling price not available"
        opp["evidence"] = _evidence(sell, None, demo)
        return without_profit({"action": verdict.NO_MATCH, "reasons": [
            reason, "Add your supplier's price to calculate the real profit"]}, 0.5)

    opp["cost_basis"], opp["assumptions"] = _cost_basis(sell, sup)
    if duty.estimate(sell.title, market, sourcing)["verified"]:
        confidence += 0.1
    if not opp["cost_basis"]["ship_known"]:
        confidence -= 0.1
    opp["confidence"] = round(max(0.3, min(confidence, 0.95)), 2)
    opp.update(economics(opp, user_settings, market, sourcing, channel))
    opp["launch"] = launch.build(sell.title, opp["profit"])
    if not demo and opp["action"] in (verdict.SOURCE, verdict.SMALL):
        opp["launch"] = await launch.polish(sell.title, opp["launch"])
    return opp


def _evidence(sell: Listing, sup: Listing | None, demo: bool) -> list[dict]:
    def row(what: str, source: str, url: str | None = None, fetched_at: float | None = None, is_demo: bool = False) -> dict:
        return {"what": what, "source": source, "url": url, "fetched_at": fetched_at, "demo": is_demo}

    rows = [row("Selling price, rating, rank", sell.source, sell.url, sell.fetched_at, demo)]
    if sup:
        rows.append(row("Supplier price, shipping, orders", sup.source, sup.url, sup.fetched_at, demo))
    return rows + [row("Import duty", "Scoute duty table (estimate)"),
                   row("Platform fees, return rates", "Scoute fee tables (estimate)")]


def rank_score(o: dict) -> float:
    if not o.get("profit"):
        return -1.0
    safety = {"HIGH": 1.0, "MEDIUM": 0.7, "LOW": 0.35}[o["failure"]["safety"]]
    momentum = 1.3 if verdict.momentum_up(o["sell"].get("rank"), o["sell"].get("rank_before")) else 1.0
    return round(o["profit"]["net"] * safety * momentum * o["confidence"], 3)
