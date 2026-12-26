"""
The labelled pages: evals/dataset.json plus the saved HTML it points to.

A page's label is what a person read on the page:
    {"price": 4392.43, "currency": "PKR"}   the price of one unit, bought new, as the page shows it
    {"no_valid_price": true}                the page has no such price
    null                                    nobody has labelled it yet, so it isn't scored
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from scrapling.parser import Selector

from app.engine.tables import fx_rate

ENGINE = Path(__file__).resolve().parent.parent
DATASET = Path(__file__).with_name("dataset.json")
KINDS = ("real", "synthetic")
SITES = ("amazon", "aliexpress")


@dataclass(frozen=True)
class Page:
    id: str
    kind: str         # "real" (saved from the site) or "synthetic" (written by hand)
    site: str
    file: str         # relative to engine/
    title: str
    case: str = ""    # what is tricky about it
    label: dict | None = None

    def __post_init__(self):
        if self.kind not in KINDS or self.site not in SITES:
            raise ValueError(f"{self.id}: kind must be one of {KINDS} and site one of {SITES}")
        if self.label is not None:
            check_label(self.id, self.label)

    @property
    def price_usd(self) -> float | None:
        """The label in dollars, converted with the same table the extractor uses. None means no valid price."""
        if "price" not in self.label:
            return None
        return round(self.label["price"] * fx_rate(self.label["currency"]), 2)

    @cached_property
    def html(self) -> str:
        return (ENGINE / self.file).read_text(encoding="utf-8", errors="ignore")

    def parse(self) -> Selector:
        return Selector(self.html)


def check_label(page_id: str, label: dict) -> None:
    if label == {"no_valid_price": True}:
        return
    price, currency = label.get("price"), label.get("currency")
    valid = set(label) == {"price", "currency"} and isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0
    if not valid or fx_rate(str(currency)) is None:
        raise ValueError(f"{page_id}: a label is a price with a supported currency, no_valid_price, or null. Got {label}")


def load(path: Path = DATASET) -> list[Page]:
    pages = [Page(**entry) for entry in json.loads(path.read_text(encoding="utf-8"))["pages"]]
    if len({p.id for p in pages}) != len(pages):
        raise ValueError("Page ids must be unique")
    return pages


def save(pages: list[Page], path: Path = DATASET) -> None:
    fields = ("id", "kind", "site", "file", "title", "case", "label")
    entries = [{f: getattr(p, f) for f in fields} for p in pages]
    path.write_text(json.dumps({"pages": entries}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
