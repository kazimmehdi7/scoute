from __future__ import annotations

import hashlib
import secrets
import time

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .clock import utc_today
from .config import PLANS, settings
from .db import get_db
from .models import Usage, User, Workspace

SESSION_SECONDS = 30 * 24 * 60 * 60

bearer = HTTPBearer(auto_error=False)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_token() -> tuple[str, str]:
    """For email links: (raw token to send, hash to store). The raw token is never saved."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def check_pw(pw: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), h.encode())
    except ValueError:
        return False


def token_for(user: User) -> str:
    return jwt.encode({"sub": user.id, "tv": user.token_version, "exp": int(time.time()) + SESSION_SECONDS},
                      settings.jwt_secret, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(401, "Log in to continue")
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Your session expired. Log in again.") from None
    user = db.get(User, payload.get("sub", ""))
    if not user:
        raise HTTPException(401, "Account not found")
    # The version changes on password reset and "log out everywhere", which signs out older tokens.
    if payload.get("tv", 0) != user.token_version:
        raise HTTPException(401, "Your session was signed out. Log in again.")
    return user


def plan(user: User) -> dict:
    return PLANS.get(user.plan, PLANS["free"])


def current_admin(user: User = Depends(current_user)) -> User:
    """Operators listed in ADMIN_EMAILS. The address must be verified, or anyone could sign up with it."""
    if user.email not in settings.admin_emails or not user.email_verified:
        raise HTTPException(404, "Not found")
    return user


def workspace_for(user: User, workspace_id: str | None, db: Session) -> Workspace:
    query = select(Workspace).where(Workspace.owner_id == user.id)
    query = query.where(Workspace.id == workspace_id) if workspace_id else query.where(Workspace.is_default)
    ws = db.execute(query).scalar_one_or_none()
    if not ws:
        raise HTTPException(404, "Workspace not found")
    return ws


def use_search(user: User, db: Session) -> int:
    """Count one search against today's allowance and return how many are left.

    The limit is checked inside the UPDATE, so parallel requests can't slip past it.
    """
    today, limit = utc_today(), plan(user)["searches_per_day"]
    mine = (Usage.user_id == user.id, Usage.day == today)
    if db.scalar(select(Usage.id).where(*mine)) is None:
        try:
            db.add(Usage(user_id=user.id, day=today, searches=0))
            db.commit()
        except IntegrityError:   # a parallel request created the row first
            db.rollback()
    used = db.scalar(update(Usage).where(*mine, Usage.searches < limit).values(searches=Usage.searches + 1)
                     .returning(Usage.searches))
    db.commit()
    if used is None:
        raise HTTPException(429, f"You've used all {limit} searches for today on the {user.plan.title()} plan.")
    return limit - used
