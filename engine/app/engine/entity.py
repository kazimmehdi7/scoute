"""
Structured Product Entity & Spec Extractor.
Extracts canonical product nouns, materials, dimensions/specifications, pack quantities,
and product noun clusters from noisy e-commerce marketplace titles.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from ..sources.risk import find_brand

# Common materials in e-commerce products
MATERIALS: set[str] = {
    "silicone", "stainless steel", "stainless", "bamboo", "wooden", "wood", "ceramic",
    "glass", "cast iron", "aluminum", "aluminium", "plastic", "leather", "cotton",
    "linen", "microfiber", "nylon", "polyester", "silk", "wool", "canvas", "titanium",
    "carbon fiber", "rubber", "latex", "acrylic", "brass", "copper", "porcelain", "zinc",
    "memory foam", "velvet", "fleece", "mesh", "neoprene", "stone", "marble", "granite"
}

# Marketing buzzwords & noise tokens to remove from search query creation
NOISE_WORDS: set[str] = {
    "upgraded", "upgrade", "newest", "2024", "2025", "2026", "2027", "hot", "best", "top",
    "premium", "luxury", "high quality", "quality", "pro", "professional", "great", "perfect",
    "super", "ultra", "extra", "multi-functional", "multifunctional", "durable", "heavy duty",
    "portable", "collapsible", "foldable", "reusable", "disposable", "universal", "adjustable",
    "ergonomic", "modern", "fashion", "stylish", "creative", "cute", "essential", "must have",
    "non-stick", "nonstick", "heat resistant", "heat-resistant", "easy clean", "food grade"
}

# Synonymous Product Noun Clusters (Cluster ID -> Set of equivalent terms)
NOUN_CLUSTERS: dict[str, set[str]] = {
    "mat": {"mat", "mats", "pad", "pads", "sheet", "sheets", "liner", "liners", "sling", "slings"},
    "utensil_spatula": {"spatula", "spatulas", "scraper", "scrapers", "turner", "turners", "flipper"},
    "utensil_spoon": {"spoon", "spoons", "ladle", "ladles", "scoop", "scoops"},
    "utensil_tongs": {"tong", "tongs", "pincer", "clamp"},
    "utensil_whisk": {"whisk", "whisks", "beater", "mixer"},
    "cutter_knife": {"knife", "knives", "cutter", "cutters", "slicer", "slicers", "chopper", "choppers", "blade", "blades"},
    "drinkware": {"bottle", "bottles", "tumbler", "tumblers", "cup", "cups", "flask", "flasks", "mug", "mugs", "jug", "thermos"},
    "board": {"board", "boards", "platter", "block"},
    "container": {"container", "containers", "box", "boxes", "jar", "jars", "bin", "bins", "organizer", "organizers"},
    "pet_wear": {"harness", "harnesses", "vest", "vests", "collar", "collars", "leash", "leashes"},
    "lighting": {"lamp", "lamps", "light", "lights", "lantern", "lanterns", "bulb", "bulbs", "strip"},
    "cleaning": {"brush", "brushes", "sponge", "sponges", "cloth", "cloths", "mop", "mops", "duster", "towel", "towels"},
    "bag": {"bag", "bags", "pouch", "pouches", "backpack", "backpacks", "tote", "totes", "case", "cases"},
    # Yoga and desk mats fall under "mat" above. Titles with no cluster use matching.py's head-noun check.
    "fitness_band": {"band", "bands", "resistance"},
    "fitness_rope": {"rope", "ropes", "jumprope"},
    "fitness_weight": {"dumbbell", "dumbbells", "kettlebell", "kettlebells", "weight", "weights"},
    "desk_riser": {"riser", "stand", "monitor"},
    "cable": {"cable", "cables", "cord", "cords"},
    "baby_bib": {"bib", "bibs"},
    "baby_trimmer": {"trimmer", "clipper", "clippers"},
    "stroller": {"stroller", "strollers", "pram"},
}



def _any_word(terms: set[str]) -> re.Pattern:
    """One pattern matching any term as whole words, longest first ("high quality" before "quality")."""
    return re.compile(rf"\b(?:{'|'.join(map(re.escape, sorted(terms, key=lambda t: (-len(t), t))))})\b", re.I)


MATERIAL_RE = _any_word(MATERIALS)
NOISE_RE = _any_word(NOISE_WORDS)
HOUSE_BRAND_RE = _any_word({"amazon basics", "amazonbasics", "amazon essentials", "basics"})
PACK_PHRASE_RE = re.compile(r"\b(set of|pack of|lot of)\s*\d+\b|\b\d+\s*-?\s*(pack|pk|pcs|pieces|count)\b", re.I)
CLUSTER_OF: dict[str, str] = {}
for _cluster, _words in NOUN_CLUSTERS.items():
    for _word in _words:
        CLUSTER_OF.setdefault(_word, _cluster)
CLUSTER_ORDER = {cluster: i for i, cluster in enumerate(NOUN_CLUSTERS)}

# Regexes for extracting pack quantity
PACK_REGEXES: list[re.Pattern] = [
    # Most specific first: "1/2PCS" is an "order 1 or 2" selector and must not be read as "2PCS".
    re.compile(r"\b(\d{1,3})\s*/\s*\d{1,3}\s*pcs\b", re.I),
    re.compile(r"\b(?:set|pack|box|lot)\s+of\s+(\d{1,3})\b", re.I),
    re.compile(r"\b(\d{1,3})\s*[-\s]?\s*(?:pack|pk|pcs|pc|pieces|piece|count|ct|packs|sheets|mats|pairs|prs)\b", re.I),
    re.compile(r"\b(\d{1,3})\s*[-\s]?\s*in\s*[-\s]?\s*1\b", re.I),  # "3-in-1" or "3 in 1"
]

# Regexes for extracting dimensions / measurements
_NUM = r"\d+(?:\.\d+)?"
DIMENSION_REGEXES: list[re.Pattern] = [
    # 28x20 in, 60x40 cm, 16"x24"
    re.compile(rf"({_NUM}\s*(?:x|\*|by)\s*{_NUM}(?:\s*(?:x|\*|by)\s*{_NUM})?\s*(?:in|inch|inches|\"|cm|mm|ft|m)\b)", re.I),
    # 12 inch, 30cm, 500ml, 32oz, 2L, 5qt
    re.compile(rf"(\b{_NUM}\s*(?:inch|inches|\"|cm|mm|oz|fl\s*oz|ml|l|liter|liters|qt|quart|gallon|lbs|kg|g)\b)", re.I),
]


@dataclass
class ProductEntity:
    original_title: str
    canonical_query: str
    noun_cluster: str | None
    material: str | None
    pack_qty: int
    dimensions: list[str] = field(default_factory=list)
    brand_detected: str | None = None


def extract_pack_qty(title: str) -> int:
    """Extract integer pack size (e.g. '3 Pack' -> 3, 'Set of 2' -> 2). Defaults to 1."""
    t = (title or "").strip()
    for rx in PACK_REGEXES:
        m = rx.search(t)
        if m:
            val = int(m.group(1))
            if 1 <= val <= 500:
                return val
    return 1


def extract_material(title: str) -> str | None:
    """Find the primary material mentioned in the product title."""
    found = MATERIAL_RE.findall((title or "").lower())
    return max(found, key=len) if found else None


def extract_noun_cluster(title: str) -> str | None:
    """Identify the core functional product cluster (e.g. 'mat' vs 'spatula' vs 'knife')."""
    words = re.findall(r"[a-z0-9]+", (title or "").lower())
    clusters = {CLUSTER_OF[w] for w in words if w in CLUSTER_OF}
    return min(clusters, key=CLUSTER_ORDER.__getitem__) if clusters else None


def extract_dimensions(title: str) -> list[str]:
    """Find dimensions, size measurements, or volume specs."""
    t = (title or "")
    dims: list[str] = []
    for rx in DIMENSION_REGEXES:
        for m in rx.finditer(t):
            dim_str = m.group(1).strip()
            if dim_str and dim_str not in dims:
                dims.append(dim_str)
    return dims


@lru_cache(maxsize=4096)
def extract_entity(title: str) -> ProductEntity:
    """
    Parse a noisy listing title into a canonical ProductEntity for accurate search and matching.
    Cached because one supplier search compares the same few titles many times. Treat the result as read-only.
    """
    text = (title or "").strip()
    brand = find_brand(text)
    qty = extract_pack_qty(text)
    dims = extract_dimensions(text)

    # Drop leading tags like "[2026 Upgraded]", then keep the primary descriptor before any separator.
    query = re.sub(r"^[\[\(][^\]\)]+[\]\)]\s*", "", text)
    query = re.split(r"\s*[,|–—]\s*|\s+-\s+", query)[0].strip()
    if brand:
        query = re.sub(rf"(?i)\b{re.escape(brand)}\b", " ", query)
    for noise in (HOUSE_BRAND_RE, NOISE_RE, PACK_PHRASE_RE):
        query = noise.sub(" ", query)
    for dim in dims:
        query = query.replace(dim, " ")

    words = [w for w in re.sub(r"[^a-zA-Z0-9\s-]", " ", query).split()
             if len(w) > 2 and w.lower() not in {"the", "and", "for", "with", "set", "pack", "pcs"}]
    canonical = " ".join(words[:5]).lower()
    if qty > 1:
        canonical = f"{canonical} {qty}pcs"

    return ProductEntity(
        original_title=title,
        canonical_query=canonical.strip(),
        noun_cluster=extract_noun_cluster(text),
        material=extract_material(text),
        pack_qty=qty,
        dimensions=dims,
        brand_detected=brand,
    )
