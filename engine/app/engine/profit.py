"""
True Profit: per-unit net profit after every cost, plus the reverse numbers
(max supplier price, max ad cost per sale). Pure functions — no network.

Net = sell - (supplier*(1+duty) + ship + broker + flat_duty) - channel_fee
          - ad_cost - returns - buffer
"""
from __future__ import annotations

import math

from .tables import load


def _fee_rule(channel: str) -> dict:
    fees = load("channel_fees")
    return fees.get(channel) or fees["amazon"]


def channel_fee(channel: str, sell: float) -> float:
    rule = _fee_rule(channel)
    return round(max(sell * rule["pct"] + rule["fixed"], rule["min_fee"]), 2)


def net_exact(i: dict) -> float:
    """Unrounded net profit. The break-point solver calls this in a tight loop, so it builds nothing."""
    sell, rule = i["sell"], _fee_rule(i["channel"])
    landed = i["supplier"] * (1 + i["duty_rate"]) + i["ship"] + i["broker"] + i.get("flat_duty", 0.0)
    fee = max(sell * rule["pct"] + rule["fixed"], rule["min_fee"])
    return sell * (1 - i["ad_pct"] - i["return_rate"] - i["buffer_pct"]) - landed - fee


def compute(i: dict) -> dict:
    """i: sell, supplier, ship, duty_rate, flat_duty, broker, channel, ad_pct, return_rate, buffer_pct, target_pct"""
    sell = float(i["sell"])
    supplier, ship, broker = round(i["supplier"], 2), round(i["ship"], 2), round(i["broker"], 2)
    duty = round(i["supplier"] * i["duty_rate"] + i.get("flat_duty", 0.0), 2)
    landed = round(i["supplier"] + i["ship"] + duty + i["broker"], 2)
    fees = channel_fee(i["channel"], sell)
    ads = round(sell * i["ad_pct"], 2)
    returns = round(sell * i["return_rate"], 2)
    buffer = round(sell * i["buffer_pct"], 2)
    net = round(sell - landed - fees - ads - returns - buffer, 2)
    target = round(sell * i["target_pct"], 2)

    fixed_ex_supplier = i["ship"] + i["broker"] + i.get("flat_duty", 0.0) + fees + ads + returns + buffer
    max_buy = round((sell - fixed_ex_supplier - target) / (1 + i["duty_rate"]), 2)
    max_ads = round(sell - landed - fees - returns - buffer - target, 2)

    return {
        "sell": sell, "supplier": supplier, "ship": ship, "duty": duty, "broker": broker, "landed": landed,
        "fees": fees, "ads": ads, "returns": returns, "buffer": buffer, "net": net,
        "margin": round(net / sell, 4) if sell else 0.0, "target": target,
        "max_buy_price": max_buy, "max_ad_per_sale": max_ads,
        "lines": [
            {"key": "sell",     "label": "Selling price",          "amount": sell},
            {"key": "supplier", "label": "Supplier price",         "amount": -supplier},
            {"key": "ship",     "label": "Shipping to customer",   "amount": -ship},
            {"key": "duty",     "label": "Import duty (estimate)", "amount": -duty},
            {"key": "broker",   "label": "Customs / postal fee",   "amount": -broker},
            {"key": "fees",     "label": "Platform fees",          "amount": -fees},
            {"key": "ads",      "label": "Ad cost per sale",       "amount": -ads},
            {"key": "returns",  "label": "Returns allowance",      "amount": -returns},
            {"key": "buffer",   "label": "Uncertainty buffer",     "amount": -buffer},
        ],
    }


def price_curve(i: dict, points: int = 31) -> list[dict]:
    """Net profit at selling prices from a quarter to 1.75 times today's, with every other input unchanged."""
    prices = [round(i["sell"] * (0.25 + 1.5 * n / (points - 1)), 2) for n in range(points)]
    return [{"price": price, "net": compute({**i, "sell": price})["net"]} for price in prices]


def breakeven_units(net: float, budget: float) -> int | None:
    """Units needed to earn back a test budget (ads + samples)."""
    if net <= 0 or not budget:
        return None
    return math.ceil(budget / net)
