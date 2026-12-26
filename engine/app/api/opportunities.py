"""The daily list and a single product's full breakdown."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import jobs
from ..auth import current_user, plan, workspace_for
from ..config import PLANS
from ..db import get_db
from ..engine import analyze
from ..engine.profit import breakeven_units, price_curve
from ..engine.tables import load
from ..models import Opportunity, User
from ..ratelimit import rate_limit
from ..services.feed import feed_for, unlocked_ids
from ..services.sourcing import personalize
from .schemas import CalculateIn, Overrides, RecalcIn
from .serializers import card, detail
from .workspaces import brief_of

router = APIRouter()

USER_CONFIDENCE, USER_MATCH = 0.7, 0.75   # numbers the user confirmed count as at least this certain


def load_opportunity(oid: str, user: User, workspace_id: str | None, db: Session) -> tuple[Opportunity, dict, dict]:
    """(row, the product with this user's numbers, their brief)"""
    row = db.get(Opportunity, oid)
    if not row:
        raise HTTPException(404, "This opportunity is no longer available")
    brief = brief_of(workspace_for(user, workspace_id, db), user)
    return row, personalize(row.data, user.settings, brief), brief


def apply_overrides(inputs: dict, overrides: Overrides) -> dict:
    """Replace known inputs with the user's own numbers."""
    out = dict(inputs)
    for key, value in overrides.items():
        if key not in inputs or value in (None, ""):
            continue
        if key == "channel":
            if value not in load("channel_fees"):
                raise HTTPException(400, "Unknown sales channel")
        elif isinstance(value, str):
            raise HTTPException(400, f"{key} must be a number")
        out[key] = value
    if out["sell"] <= 0:
        raise HTTPException(400, "Enter a selling price above zero")
    return out


@router.get("/feed")
def feed(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    brief = brief_of(workspace_for(user, workspace_id, db), user)
    items = feed_for(db, brief, user.settings)
    unlocked = unlocked_ids(items, user.plan)
    return {"items": [card(row, data, full=row.id in unlocked) for row, data in items],
            "date": max((row.feed_date for row, _ in items), default=None), "brief": brief, "total": len(items),
            "free_limit": PLANS["free"]["feed_items"], "building": jobs.status()["running"]["batch"]}


@router.get("/opportunities/{oid}")
def get_opportunity(oid: str, workspace_id: str | None = None, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    row, data, brief = load_opportunity(oid, user, workspace_id, db)
    # Product checks are always shown in full; the free plan's daily list is limited to its top items.
    full = (plan(user)["full_detail"] or row.origin == "search"
            or row.id in unlocked_ids(feed_for(db, brief, user.settings), user.plan))
    out = detail(row, data, full)
    if full and data["profit"]:
        out["breakeven"] = {"budget": brief["budget"], "units": breakeven_units(data["profit"]["net"], brief["budget"])}
        out["price_curve"] = price_curve(data["inputs"])
    return out


@router.post("/opportunities/{oid}/recalc")
def recalc(oid: str, body: RecalcIn, workspace_id: str | None = None, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    """Recalculate with the user's own numbers (their supplier price, ad cost, duty rate…)."""
    if not plan(user)["full_detail"]:
        raise HTTPException(403, "Editing the numbers is part of the Pro plan.")
    _, data, brief = load_opportunity(oid, user, workspace_id, db)
    if data["mode"] not in data["risk"]["modes"]:
        raise HTTPException(400, data["risk"]["reason"] or "This product can't be sold this way")
    sell, base, overrides = data["sell"], data["inputs"], body.overrides
    if not base:   # no supplier was matched: build the numbers from the price the user enters
        price = overrides.get("sell") or sell.get("price")
        if not isinstance(overrides.get("supplier"), float) or not isinstance(price, float):
            raise HTTPException(400, "Enter the selling price and your supplier's price to calculate profit")
        ship = overrides.get("ship")
        base, _ = analyze.build_inputs(price, overrides["supplier"], ship if isinstance(ship, float) else analyze.DEFAULT_SHIP,
                                       data["category"], sell["title"], user.settings, brief["channel"],
                                       brief["market"], brief["sourcing"], data["mode"])
    inputs = apply_overrides(base, overrides)
    return {"inputs": inputs, "price_curve": price_curve(inputs), **analyze.evaluate(
        inputs, max(data.get("confidence", 0), USER_CONFIDENCE), max(data.get("match_confidence", 0), USER_MATCH),
        sell.get("rank"), sell.get("rank_before"))}


@router.post("/calculate", dependencies=[Depends(rate_limit("calculate", 240, 60))])
def calculate(body: CalculateIn):
    """The public calculator: the same maths as the app, for numbers anyone types in. Stores nothing."""
    inputs, duty_info = analyze.build_inputs(body.sell, body.supplier, body.ship, "default", body.title,
                                             {"ad_cost_pct": body.ad_pct}, body.channel, body.market, body.sourcing, "dropship")
    return {"duty": duty_info, "price_curve": price_curve(inputs), **analyze.evaluate(inputs, 1.0, 1.0)}
