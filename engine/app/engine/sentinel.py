"""
Margin Sentinel: is your ad cost still below what the product can afford?

Compares the highest ad cost per sale that still leaves your target profit (max CPA) with what you
actually pay per sale. Everything here comes from the product's own numbers: tracked prices, duty,
fees, and the CPA the user reports. Without a reported CPA it uses their planned ad budget and says so.
"""
from __future__ import annotations

from .failure import analyse
from .profit import compute, net_exact

COMFORTABLE_HEADROOM = 0.10   # headroom of 10%+ of the selling price counts as thriving


def breakeven_price(inputs: dict) -> float | None:
    """Lowest selling price that doesn't lose money, or None when no price up to 10x today's would work."""
    lo, hi = 0.0, inputs["sell"] * 10
    if net_exact({**inputs, "sell": hi}) <= 0:
        return None
    for _ in range(40):
        mid = (lo + hi) / 2
        if net_exact({**inputs, "sell": mid}) > 0:
            hi = mid
        else:
            lo = mid
    return round(hi, 2)


def health(inputs: dict, reported_cpa: float | None = None) -> dict:
    """Threat level, ad headroom, and what to do about it."""
    if reported_cpa is not None and inputs["sell"]:
        inputs = {**inputs, "ad_pct": reported_cpa / inputs["sell"]}   # the user's real ad cost, not the plan
    p, safety = compute(inputs), analyse(inputs)["safety"]
    net, max_cpa, cpa = p["net"], p["max_ad_per_sale"], p["ads"]
    headroom = round(max_cpa - cpa, 2)
    reasons: list[str] = []
    actions: list[str] = []

    if net <= 0:
        level = "CRITICAL"
        reasons.append(f"Every sale loses ${abs(net):.2f} after all costs.")
        # Ad cost per sale is a dollar amount: raising the price doesn't raise it.
        floor = breakeven_price({**inputs, "ad_pct": 0.0, "broker": inputs["broker"] + cpa})
        actions.append("Pause ads until the numbers change."
                       + (f" You break even at a price of ${floor:.2f}." if floor else ""))
    elif headroom < 0:
        level = "WARNING"
        reasons.append(f"You keep ${net:.2f} per sale, below your ${p['target']:.2f} target.")
        actions.append(f"Bring ad cost per sale from ${cpa:.2f} down to ${max_cpa:.2f}." if max_cpa > 0
                       else "Even with no ad spend this misses your target: raise the price or cut supplier cost.")
    elif safety == "LOW":
        level = "WARNING"
        reasons.append("A move of less than 10% in price, supplier cost or ad cost would wipe out the profit.")
    elif headroom >= p["sell"] * COMFORTABLE_HEADROOM:
        level = "THRIVING"
        reasons.append(f"You keep ${net:.2f} per sale and could pay ${headroom:.2f} more per sale for ads.")
        actions.append(f"There is room to scale ads while cost per sale stays under ${max_cpa:.2f}.")
    else:
        level = "STABLE"
        reasons.append(f"You keep ${net:.2f} per sale, at or above your target.")
        actions.append(f"Keep ad cost per sale at or below ${max_cpa:.2f}.")

    if level in ("CRITICAL", "WARNING") and 0 < p["max_buy_price"] < p["supplier"]:
        actions.append(f"Negotiate the supplier price from ${p['supplier']:.2f} to ${p['max_buy_price']:.2f}.")
    if reported_cpa is None:
        actions.append("Enter your real ad cost per sale. Until then this uses your planned ad budget.")

    return {"threat_level": level, "net_profit": net, "margin": p["margin"], "max_cpa": max_cpa, "cpa": cpa,
            "cpa_reported": reported_cpa is not None, "headroom": headroom, "safety": safety,
            "reasons": reasons, "recommendations": actions[:3]}
