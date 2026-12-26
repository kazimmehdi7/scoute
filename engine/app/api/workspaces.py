"""Workspaces, their sourcing brief, and the client report."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import current_user, plan, workspace_for
from ..clock import utcnow
from ..config import settings
from ..db import get_db
from ..engine import duty
from ..models import User, WatchItem, Workspace
from ..services.feed import feed_for
from .schemas import Brief, WorkspaceIn
from .serializers import card, watch_out

router = APIRouter()

DEFAULT_BRIEF = Brief(categories=["kitchen", "pet", "home"]).model_dump()
REPORT_ITEMS = 10


def workspace_out(w: Workspace) -> dict:
    return {"id": w.id, "name": w.name, "client_name": w.client_name, "logo_url": w.logo_url,
            "is_default": w.is_default, "brief": w.brief or {}, "has_brief": bool(w.brief)}


def brief_of(ws: Workspace, user: User) -> dict:
    """The workspace's brief, trimmed to what the current plan includes (it may have been downgraded)."""
    brief = {**DEFAULT_BRIEF, **(ws.brief or {})}
    return {**brief, "categories": brief["categories"][:plan(user)["categories"]]}


@router.post("/workspaces")
def create_workspace(body: WorkspaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    count = db.scalar(select(func.count()).select_from(Workspace).where(Workspace.owner_id == user.id))
    if count >= plan(user)["workspaces"]:
        raise HTTPException(403, "Your plan has no more client workspaces. Business includes 5.")
    ws = Workspace(owner_id=user.id, brief={}, **body.model_dump())
    db.add(ws)
    db.commit()
    return workspace_out(ws)


@router.patch("/workspaces/{wid}")
def edit_workspace(wid: str, body: WorkspaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, wid, db)
    ws.name, ws.client_name, ws.logo_url = body.name, body.client_name, body.logo_url
    db.commit()
    return workspace_out(ws)


@router.delete("/workspaces/{wid}")
def delete_workspace(wid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, wid, db)
    if ws.is_default:
        raise HTTPException(400, "Your main workspace can't be deleted")
    db.delete(ws)
    db.commit()
    return {"ok": True}


@router.put("/workspaces/{wid}/brief")
def save_brief(wid: str, body: Brief, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ws = workspace_for(user, wid, db)
    categories = [c for c in dict.fromkeys(body.categories) if c in settings.feed_categories]
    if not categories:
        raise HTTPException(400, "Pick at least one category")
    ws.brief = {**body.model_dump(), "categories": categories[:plan(user)["categories"]]}
    db.commit()
    return workspace_out(ws)


@router.get("/workspaces/{wid}/report")
def report(wid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not plan(user)["reports"]:
        raise HTTPException(403, "Client reports are part of the Business plan.")
    ws = workspace_for(user, wid, db)
    items = feed_for(db, brief_of(ws, user), user.settings)
    watched = db.scalars(select(WatchItem).where(WatchItem.workspace_id == ws.id).order_by(WatchItem.created_at.desc()))
    return {"workspace": workspace_out(ws), "generated_at": utcnow().isoformat(),
            "feed_date": max((row.feed_date for row, _ in items), default=None),
            "opportunities": [card(row, data, full=True) for row, data in items[:REPORT_ITEMS]],
            "watchlist": [watch_out(w) for w in watched], "demo": settings.demo, "duty_as_of": duty.version()}
