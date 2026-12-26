"""Watchlist, alerts and the Margin Sentinel."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import jobs
from ..auth import current_user, plan, workspace_for
from ..clock import utc_today, utcnow
from ..db import get_db
from ..engine import sentinel
from ..models import Alert, SentinelProduct, User, WatchItem, Workspace
from ..ratelimit import rate_limit
from ..services.monitoring import summarize, tracked_inputs, update_sentinel
from .opportunities import apply_overrides, load_opportunity
from .schemas import CpaIn, SentinelIn, WatchIn
from .serializers import sentinel_out, watch_out

router = APIRouter()

INPUT_KEYS = ("sell", "supplier", "ship", "duty_rate", "flat_duty", "broker", "channel", "ad_pct", "return_rate",
              "buffer_pct", "target_pct")
refresh_limit = rate_limit("refresh", 4, 600)


def _start_tracking(model, limit_key: str, what: str, body: WatchIn, user: User, db: Session):
    """Shared checks for adding a product: (workspace, opportunity row, inputs to track, existing item or None)."""
    limit = plan(user)[limit_key]
    if limit == 0:
        raise HTTPException(403, f"{what} is part of the Pro plan.")
    ws = workspace_for(user, body.workspace_id, db)
    row, data, _ = load_opportunity(body.opportunity_id, user, ws.id, db)
    existing = db.scalar(select(model).where(model.workspace_id == ws.id, model.opportunity_id == row.id))
    if existing:
        return ws, row, {}, existing
    count = db.scalar(select(func.count()).select_from(model).join(Workspace, Workspace.id == model.workspace_id)
                      .where(Workspace.owner_id == user.id))
    if count >= limit:
        raise HTTPException(403, f"Your plan tracks up to {limit} products here. Remove one to add another.")
    if data["inputs"]:
        inputs = apply_overrides(data["inputs"], body.overrides)
    elif {"sell", "supplier", "ship", "duty_rate", "channel"} <= body.overrides.keys():
        # No supplier was matched and the user entered their own numbers on the product page.
        inputs = apply_overrides(dict.fromkeys(INPUT_KEYS, 0.0), body.overrides)
    else:
        raise HTTPException(400, "Only products with a calculated profit can be tracked")
    return ws, row, tracked_inputs(data, inputs), None


def _owned(model, item_id: str, user: User, db: Session):
    item = db.scalar(select(model).join(Workspace, Workspace.id == model.workspace_id)
                     .where(model.id == item_id, Workspace.owner_id == user.id))
    if not item:
        raise HTTPException(404, "Not found")
    return item


# ---------------------------------------------------------------- watchlist
@router.get("/watchlist")
def watchlist(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, workspace_id, db)
    items = db.scalars(select(WatchItem).where(WatchItem.workspace_id == ws.id).order_by(WatchItem.created_at.desc()))
    return [watch_out(w) for w in items]


@router.post("/watchlist")
def add_watch(body: WatchIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws, row, inputs, existing = _start_tracking(WatchItem, "watch_items", "Watching products", body, user, db)
    if existing:
        return {"id": existing.id, "already": True}
    result = summarize(inputs)
    item = WatchItem(workspace_id=ws.id, opportunity_id=row.id, title=row.title, asin=row.asin, inputs=inputs,
                     last_result=result, last_checked=utcnow(),
                     history=[{"date": utc_today().isoformat(), "net": result["net"], "action": result["action"]}])
    db.add(item)
    db.commit()
    return {"id": item.id}


@router.post("/watchlist/refresh", dependencies=[Depends(refresh_limit)])
def refresh_watch(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Check this workspace's prices now instead of waiting for the daily run."""
    jobs.submit("watch", workspace_for(user, workspace_id, db).id)
    return {"ok": True}


@router.delete("/watchlist/{item_id}")
def remove_watch(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(WatchItem, item_id, user, db))
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- alerts
@router.get("/alerts")
def alerts(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, workspace_id, db)
    rows = db.scalars(select(Alert).where(Alert.workspace_id == ws.id).order_by(Alert.created_at.desc()).limit(50))
    return [{"id": a.id, "kind": a.kind, "title": a.title, "body": a.body, "read": a.read,
             "created_at": a.created_at.isoformat()} for a in rows]


@router.post("/alerts/read")
def read_alerts(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, workspace_id, db)
    db.execute(update(Alert).where(Alert.workspace_id == ws.id, Alert.read.is_(False)).values(read=True))
    db.commit()
    return {"ok": True}


# ---------------------------------------------------------------- sentinel
@router.get("/sentinel")
def list_sentinel(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, workspace_id, db)
    rows = db.scalars(select(SentinelProduct).where(SentinelProduct.workspace_id == ws.id))
    order = {"CRITICAL": 0, "WARNING": 1, "STABLE": 2, "THRIVING": 3}
    items = sorted(map(sentinel_out, rows), key=lambda i: (order[i["health"]["threat_level"]], i["health"]["headroom"]))
    levels = [i["health"]["threat_level"] for i in items]
    return {"items": items, "kpis": {"monitored": len(items), "critical": levels.count("CRITICAL"),
                                     "warning": levels.count("WARNING"),
                                     "using_real_cpa": sum(i["reported_cpa"] is not None for i in items)}}


@router.post("/sentinel")
def add_sentinel(body: SentinelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws, row, inputs, existing = _start_tracking(SentinelProduct, "sentinel_items", "The Margin Sentinel", body, user, db)
    # One entry per product: the same ASIN can appear in several daily lists under different ids.
    asin = row.asin or f"NOASIN-{row.id}"
    existing = existing or db.scalar(select(SentinelProduct).where(SentinelProduct.workspace_id == ws.id,
                                                                   SentinelProduct.asin == asin))
    if existing:
        return {"id": existing.id, "already": True}
    level = sentinel.health(inputs, body.reported_cpa)["threat_level"]
    sp = SentinelProduct(workspace_id=ws.id, opportunity_id=row.id, title=row.title, asin=asin,
                         sku=body.sku or f"SKU-{(row.asin or row.id)[-6:]}", reported_cpa=body.reported_cpa, threat_level=level)
    update_sentinel(sp, inputs)
    db.add(sp)
    db.commit()
    return {"id": sp.id, "threat_level": sp.threat_level}


@router.post("/sentinel/refresh", dependencies=[Depends(refresh_limit)])
def refresh_sentinel(workspace_id: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    jobs.submit("sentinel", workspace_for(user, workspace_id, db).id)
    return {"ok": True}


@router.patch("/sentinel/{item_id}")
def report_cpa(item_id: str, body: CpaIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Save what the user really pays per sale in ads (null goes back to their planned budget)."""
    sp = _owned(SentinelProduct, item_id, user, db)
    sp.reported_cpa = body.reported_cpa
    update_sentinel(sp, sp.inputs)
    db.commit()
    return sentinel_out(sp)


@router.delete("/sentinel/{item_id}")
def remove_sentinel(item_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(SentinelProduct, item_id, user, db))
    db.commit()
    return {"ok": True}
