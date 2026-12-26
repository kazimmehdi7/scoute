"""Check any product: starts a background job the frontend polls."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import jobs
from ..auth import current_user, use_search
from ..db import get_db
from ..models import Opportunity, SearchJob, User
from .schemas import SearchIn
from .serializers import card

router = APIRouter()

RESULT_ORDER = {"SOURCE": 0, "SOURCE_SMALL": 1, "AFFILIATE": 1, "WAIT": 2, "NO_MATCH": 3, "SKIP": 4}


@router.post("/search")
def start_search(body: SearchIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    remaining = use_search(user, db)
    job = SearchJob(user_id=user.id, query=body.query.strip(), mode=body.mode)
    db.add(job)
    db.commit()
    jobs.submit("search", job.id)
    return {"job_id": job.id, "remaining_today": remaining}


@router.get("/search/{job_id}")
def search_status(job_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = db.get(SearchJob, job_id)
    if not job or job.user_id != user.id:
        raise HTTPException(404, "Search not found")
    items = []
    if job.status == "done" and job.result_ids:
        rows = db.scalars(select(Opportunity).where(Opportunity.id.in_(job.result_ids)))
        items = sorted((card(row, row.data, full=True) for row in rows),
                       key=lambda c: (RESULT_ORDER[c["action"]], -(c["net"] or 0)))
    return {"status": job.status, "progress": job.progress, "error": job.error, "query": job.query, "items": items}
