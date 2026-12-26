"""Health check, public metadata, and operator endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .. import jobs
from ..auth import current_admin
from ..config import PLANS, settings
from ..db import get_db
from ..engine import duty
from ..engine.tables import load
from ..models import FeedRun

router = APIRouter()


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"ok": True}


@router.get("/meta")
def meta():
    categories, fees = load("categories"), load("channel_fees")
    return {"categories": [{"id": c, "label": categories[c]["label"]} for c in settings.feed_categories],
            "channels": {k: v["label"] for k, v in fees.items() if not k.startswith("_")},
            "plans": PLANS, "demo": settings.demo, "duty_as_of": duty.version()}


@router.post("/admin/run/{job}", dependencies=[Depends(current_admin)])
def run_job(job: str):
    if job not in jobs.BATCH_JOBS:
        raise HTTPException(400, f"Use one of: {', '.join(jobs.BATCH_JOBS)}")
    jobs.submit(job)
    return {"queued": job}


@router.get("/admin/status", dependencies=[Depends(current_admin)])
def status(db: Session = Depends(get_db)):
    """Recent feed builds and worker queues: the first place to look when the daily list seems off."""
    runs = db.scalars(select(FeedRun).order_by(FeedRun.started_at.desc()).limit(20))
    return {"jobs": jobs.status(), "feed_runs": [
        {"category": r.category, "status": r.status, "candidates": r.candidates, "published": r.published,
         "notes": r.notes, "started_at": r.started_at.isoformat()} for r in runs]}
