"""Import duty estimate for a product title + origin + market."""
from __future__ import annotations

import re
from functools import lru_cache

from .tables import fx_rate, load


@lru_cache(maxsize=1)
def _rules() -> list[tuple[re.Pattern, dict]]:
    """Whole-word keyword patterns, so "cat" doesn't match "delicate" or "pet" match "carpet"."""
    return [(re.compile(rf"\b(?:{'|'.join(map(re.escape, rule['keywords']))})s?\b"), rule)
            for rule in load("duty_rates")["rules"]]


def _no_duty(mode: str, label: str) -> dict:
    return {"mode": mode, "rate": 0.0, "low": 0.0, "high": 0.0, "flat_usd": 0.0, "hts": "—",
            "label": label, "verified": False, "source": None}


def estimate(title: str, market: str = "US", sourcing: str = "china") -> dict:
    table = load("duty_rates")
    if sourcing == "domestic":
        return _no_duty("none", "Domestic purchase — no import duty")
    if sourcing == "us_warehouse":
        return _no_duty("included", "Duty paid by the US warehouse supplier (included in their price)")
    if market == "EU":
        flat = round(table["eu_flat_duty_eur_per_item"] * fx_rate("EUR"), 2)
        return {**_no_duty("flat", "EU flat duty per item (from 1 Jul 2026)"), "flat_usd": flat, "verified": True}

    text = (title or "").lower()
    rule = next((rule for pattern, rule in _rules() if pattern.search(text)), table["default"])
    low, high = rule["china"] if sourcing == "china" else rule["other"]
    return {"mode": "ad_valorem", "rate": round((low + high) / 2, 4), "low": low, "high": high, "flat_usd": 0.0,
            "hts": rule["hts"], "label": rule["label"], "verified": bool(rule.get("verified")),
            "source": table.get("_sources", {}).get(rule.get("source", ""))}


def version() -> str:
    return load("duty_rates").get("_as_of", "")
