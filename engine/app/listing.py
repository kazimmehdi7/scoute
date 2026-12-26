"""One shape for every marketplace and supplier listing."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any

SELL, SUPPLY = "sell", "supply"


@dataclass
class Listing:
    source: str
    side: str
    source_id: str
    title: str
    url: str
    price: float | None = None
    price_max: float | None = None
    original_currency: str = "USD"
    brand: str | None = None
    rating: float | None = None
    review_count: int | None = None
    sold_count: int | None = None
    shipping_cost: float | None = None
    shipping_days: str | None = None
    is_sponsored: bool = False
    has_prime: bool = False
    image_url: str | None = None
    affiliate_url: str | None = None
    rank: int | None = None
    rank_before: int | None = None
    confidence: float = 0.5
    raw: dict[str, Any] = field(default_factory=dict)
    fetched_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Listing:
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
