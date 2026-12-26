"""Loads the editable data tables in app/data/. Tables are cached: restart after editing one."""
from __future__ import annotations

import json
from functools import cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@cache
def load(name: str) -> dict:
    return json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))


def fx_rate(currency: str) -> float | None:
    """US dollars per one unit of `currency`, or None when the currency isn't supported."""
    return load("fx_rates").get(currency)
