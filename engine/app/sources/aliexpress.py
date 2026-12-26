"""
AliExpress supplier listings: search results and a single item's current price.

Prices shown only to new shoppers or for bundles are never used as the supplier cost,
because repeat orders don't get them.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from typing import Any

from ..engine.entity import extract_entity, extract_pack_qty
from ..engine.tables import fx_rate
from ..extract import extract_price
from ..fetch import BlockedError, browser_get, dump_page, looks_blocked
from ..listing import SUPPLY, Listing

logger = logging.getLogger(__name__)

ITEM_SELECTORS = [
    "[class*='search-item-card-wrapper']",
    "[class*='list--gallery--']",
    "[class*='multi--container']",
    "[class*='product-snippet']",
    "a[href*='/item/']",
]

_CURRENCY = {"rs": "PKR", "rs.": "PKR", "pkr": "PKR", "$": "USD", "us$": "USD", "usd": "USD",
             "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP"}

_NUM_GAPS = re.compile(r"(\d)\s*([.,])\s*(?=\d)")
_RS = re.compile(r"(Rs\.?|PKR|US\s?\$|\$|€|£|USD)\s?(\d[\d,]*(?:\.\d{1,2})?)", re.I)
_ID_RES = [
    re.compile(r"/item/(\d{8,20})"),
    re.compile(r"productIds=(\d{8,20})"),
    re.compile(r"x_object_id%3A(\d{8,20})"),
]
_NPI = re.compile(r"pdp_npi=[^&]*?%21([A-Z]{3})%21([\d.]+)%21([\d.]+)%21")
_SOLD = re.compile(r"(\d+(?:\.\d+)?)\s*(k|m)?\+?\s*sold", re.I)

BLOCK_MARKERS = (
    "punish", "slide to verify", "x5sec", "captcha",
    "access denied", "unusual traffic", "verify you are human",
)

MAX_RETRIES = 2
BASE_DELAY = 1.8
MAX_DELAY = 25.0
JITTER = 0.6


def cost_query(title: str) -> str:
    """Marketplace title -> supplier search query, built by the same extractor that scores the matches."""
    q = extract_entity(title).canonical_query
    return q or (title or "").strip()[:60]


def _usd(sym: str, num: str) -> float | None:
    rate = fx_rate(_CURRENCY.get(sym.lower().replace(" ", ""), ""))
    if not rate:
        return None
    try:
        v = round(float(num.replace(",", "")) * rate, 2)
    except ValueError:
        return None
    return v if 0.10 <= v <= 999 else None


def _sold(text: str) -> int | None:
    m = _SOLD.search((text or "").lower().replace(",", ""))
    if not m:
        return None
    mult = {"k": 1_000, "m": 1_000_000}.get((m.group(2) or "").lower(), 1)
    return int(float(m.group(1)) * mult)


def _card_text(card) -> str:
    raw = " ".join(card.css("*::text").getall())
    text = re.sub(r"\s+", " ", raw)
    return _NUM_GAPS.sub(r"\1\2", text)


def _is_blocked(page) -> bool:
    return looks_blocked(page, BLOCK_MARKERS)


async def _backoff(attempt: int) -> None:
    delay = min(BASE_DELAY * (2 ** attempt), MAX_DELAY)
    delay *= 1 + random.uniform(-JITTER, JITTER)
    delay = max(0.5, delay)
    logger.debug("Backoff %.1fs (attempt %d)", delay, attempt + 1)
    await asyncio.sleep(delay)


async def _fetch(url: str) -> Any:
    """Load a page, retrying with a growing delay. Raises BlockedError when every try is refused."""
    for attempt in range(MAX_RETRIES + 1):
        page = await browser_get(url, "dynamic")   # browser_get already retries network errors
        if not _is_blocked(page):
            return page
        logger.warning("Blocked on attempt %d for %s", attempt + 1, url[:80])
        if attempt < MAX_RETRIES:
            await _backoff(attempt)
    dump_page("aliexpress", page, "(blocked)")
    raise BlockedError("AliExpress refused the request")


# ---------------------------------------------------------------- Card parsing

def parse_card(card) -> Listing | None:
    """One search-result card → SUPPLY Listing. Conditional prices are never used as cost."""
    hrefs = [a.attrib.get("href", "") for a in card.css("a")]
    item_id, href = None, ""
    for h in hrefs:
        for rx in _ID_RES:
            m = rx.search(h)
            if m:
                item_id, href = m.group(1), h
                break
        if item_id:
            break
    if not item_id:
        return None

    title = (
        card.css("h3::text").get()
        or card.css("[class*='title']::text").get()
        or card.css("img::attr(alt)").get()
        or ""
    ).strip()
    if len(title) < 5:
        return None

    text = _card_text(card)
    low = text.lower()

    prices: list[float] = []
    for m in _RS.finditer(text):
        before = text[max(0, m.start() - 25): m.start()].lower()
        if re.search(r"(save|saves|over|shipping|off|coupon|extra)\s*$", before):
            continue
        v = _usd(m.group(1), m.group(2))
        if v:
            prices.append(v)

    shown = prices[0] if prices else None
    original = prices[1] if len(prices) > 1 and prices[1] > prices[0] else None

    # Cross-check with embedded npi data
    npi_ok = None
    npi = _NPI.search(href)
    if npi and shown:
        cur, sale_v = npi.group(1), float(npi.group(3))
        sale_usd = _usd(cur, str(sale_v)) if cur != "USD" else sale_v
        npi_ok = bool(sale_usd and abs(sale_usd - shown) <= max(0.02, shown * 0.01))

    new_shopper = "new shoppers save" in low or "new shopper price" in low
    bundle = "bundle deals" in low or "bundledeals" in href.lower()
    conditional = new_shopper or bundle

    # Prefer non-conditional price when available
    cost = original if (conditional and original) else shown
    if cost is None:
        return None

    ship_cost: float | None = None
    free_over: float | None = None

    fm = re.search(
        r"free shipping over\s*(Rs\.?|PKR|US\s?\$|\$)\s?([\d,]+(?:\.\d+)?)",
        text, re.I,
    )
    if fm:
        free_over = _usd(fm.group(1), fm.group(2))
    elif re.search(r"\bfree shipping\b", low):
        ship_cost = 0.0

    sm = re.search(
        r"\+\s*(Rs\.?|US\s?\$|\$)\s?([\d,]+(?:\.\d+)?)\s*shipping",
        text, re.I,
    )
    if sm:
        ship_cost = _usd(sm.group(1), sm.group(2))

    rating = None
    r = (
        card.css("[class*='starRating']::text").get()
        or card.css("[class*='evaluation']::text").get()
    )
    if r:
        try:
            v = float(r.strip())
            rating = v if 0 < v <= 5 else None
        except ValueError:
            pass

    sold = next(
        (s for s in (_sold(t) for t in card.css("[class*='trade']::text").getall()) if s),
        None,
    ) or _sold(text)

    img = card.css("img::attr(src)").get()
    if img and img.startswith("//"):
        img = "https:" + img

    confidence = (
        0.55
        + (0.15 if npi_ok else 0)
        + (0.10 if rating else 0)
        + (0.10 if sold else 0)
        - (0.10 if conditional and not original else 0)
    )

    return Listing(
        source="aliexpress",
        side=SUPPLY,
        source_id=item_id,
        title=title,
        url=f"https://www.aliexpress.com/item/{item_id}.html",
        price=cost,
        rating=rating,
        sold_count=sold,
        shipping_cost=ship_cost,
        image_url=img,
        confidence=round(min(confidence, 0.95), 2),
        raw={
            "shown_price": shown,
            "original_price": original,
            "new_shopper_price": new_shopper,
            "bundle_deal": bundle,
            "cost_basis": (
                "original (shown price is conditional)" if cost != shown else "shown"
            ),
            "free_shipping_over": free_over,
            "price_crosscheck": npi_ok,
            "pack_qty": extract_pack_qty(title),
            "ad": text.rstrip().endswith(" Ad"),
        },
    )


def parse_search_page(page, limit: int = 20) -> list[Listing]:
    items = []
    for sel in ITEM_SELECTORS:
        items = page.css(sel)
        if items:
            break

    out: list[Listing] = []
    seen = set()

    for it in items:
        try:
            listing = parse_card(it)
        except Exception as e:
            logger.debug("Card skipped: %s", e.__class__.__name__)
            continue

        if listing and listing.source_id not in seen:
            seen.add(listing.source_id)
            out.append(listing)

        if len(out) >= limit:
            break

    return out


# ---------------------------------------------------------------- Public API

def search_url(query: str) -> str:
    slug = re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]", "", query.lower().replace(" ", "-"))).strip("-")
    return f"https://www.aliexpress.com/w/wholesale-{slug}.html?g=y&SearchText={slug.replace('-', '+')}"


async def search(query: str, limit: int = 6) -> list[Listing]:
    """Search AliExpress and return up to `limit` supplier listings."""
    page = await _fetch(search_url(query))
    out = parse_search_page(page, limit)

    if not out:
        dump_page("aliexpress", page, "(0 parsed)")
        logger.warning("No listings parsed for query: %s", query)

    return out


async def item_price(url: str) -> float | None:
    """Current price in USD on an item page, or None when it can't be read with confidence."""
    result = await extract_price(await _fetch(url), "aliexpress", "product", use_ai=False)
    return result.price if result.usable else None
