"""Brand / IP gate. Major brands can't be dropshipped or resold safely; affiliate is fine."""
from __future__ import annotations

import re

MAJOR_BRANDS = {
    "apple", "samsung", "sony", "microsoft", "google", "amazon", "bose", "dyson", "philips", "panasonic", "canon",
    "nikon", "dell", "hp", "lenovo", "asus", "acer", "razer", "logitech", "jbl", "sennheiser", "beats", "gopro",
    "fitbit", "yeti", "hydro flask", "hydroflask", "stanley", "contigo", "nalgene", "owala", "thermos", "camelbak",
    "nike", "adidas", "puma", "gucci", "louis vuitton", "chanel", "rolex", "under armour", "north face", "supreme",
    "lululemon", "patagonia", "columbia", "kitchenaid", "cuisinart", "instant pot", "ninja", "vitamix", "breville",
    "keurig", "nespresso", "lego", "disney", "3m", "pampers", "huggies", "kong", "olaplex", "cerave", "the ordinary",
}
RESTRICTED = ("weapon", "firearm", "ammunition", "knife set", "drug", "medication", "prescription", "alcohol",
              "tobacco", "vape", "e-cigarette", "adult", "casino", "supplement")
ACCESSORY = ("case for", "cover for", "compatible with", "replacement for", "for iphone", "for samsung", "fits ")


BRAND_RE = re.compile(rf"\b(?:{'|'.join(map(re.escape, sorted(MAJOR_BRANDS, key=lambda b: (-len(b), b))))})\b", re.I)
ALL_MODES = ["dropship", "resell", "affiliate"]


def find_brand(text: str) -> str | None:
    """The most specific major brand mentioned in the text, lowercased."""
    found = BRAND_RE.findall(text or "")
    return max(found, key=len).lower() if found else None


def evaluate(title: str, brand: str | None = None) -> dict:
    text, seller_brand = (title or "").lower(), (brand or "").lower()
    restricted = next((word for word in RESTRICTED if word in text), None)
    if restricted:
        return {"level": "blocked", "modes": [],
                "reason": f"Restricted category ({restricted}) — needs approval or licenses"}
    name = find_brand(f"{text}\n{seller_brand}")
    if not name:
        return {"level": "none", "modes": ALL_MODES, "reason": None}
    if name not in seller_brand and any(phrase in text for phrase in ACCESSORY):
        return {"level": "low", "modes": ALL_MODES,
                "reason": f"Accessory for {name.title()} — fine if you don't use their logo"}
    return {"level": "brand", "modes": ["affiliate"],
            "reason": f"{name.title()} is a major brand — trademark risk for dropship/resell. Affiliate only."}
