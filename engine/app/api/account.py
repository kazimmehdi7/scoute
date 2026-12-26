"""Sign-up, login, email verification, password reset and account settings."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import check_pw, current_user, hash_pw, hash_token, new_token, plan, token_for
from ..clock import utcnow
from ..config import settings
from ..db import get_db
from ..models import AuthToken, Usage, User, Workspace
from ..notify import email_enabled, send_email
from ..ratelimit import rate_limit
from ..services.guest import create_guest, is_guest
from .schemas import DeleteAccountIn, ForgotPasswordIn, Login, Register, ResetPasswordIn, SettingsIn, VerifyEmailIn
from .workspaces import DEFAULT_BRIEF, workspace_out

router = APIRouter()

TOKEN_TTL = {"verify_email": timedelta(hours=24), "reset_password": timedelta(hours=1)}


def user_out(user: User, db: Session) -> dict:
    workspaces = db.scalars(select(Workspace).where(Workspace.owner_id == user.id).order_by(Workspace.created_at))
    return {"id": user.id, "email": user.email, "name": user.name, "plan": user.plan, "limits": plan(user),
            "settings": user.settings, "email_verified": user.email_verified,
            "workspaces": [workspace_out(w) for w in workspaces], "demo": settings.demo, "guest": is_guest(user),
            "billing_enabled": bool(settings.stripe_secret_key), "has_subscription": bool(user.stripe_customer_id)}


def _session(user: User, db: Session) -> dict:
    return {"token": token_for(user), "user": user_out(user, db)}


def _email_link(user: User, kind: str, db: Session, tasks: BackgroundTasks) -> str | None:
    """Send a single-use link in the background. During development without an email key, return the token instead."""
    raw, token_hash = new_token()
    db.add(AuthToken(user_id=user.id, kind=kind, token_hash=token_hash, expires_at=utcnow() + TOKEN_TTL[kind]))
    db.commit()
    if not email_enabled():
        return None if settings.is_production else raw
    if kind == "verify_email":
        tasks.add_task(send_email, user.email, "Verify your Scoute email",
                       f"Confirm your email address: {settings.frontend_url}/verify-email?token={raw}")
    else:
        tasks.add_task(send_email, user.email, "Reset your Scoute password",
                       f"Reset your password: {settings.frontend_url}/reset-password?token={raw}\nExpires in 1 hour.")
    return None


def _redeem(token: str, kind: str, db: Session) -> User:
    """The user a valid link belongs to. The token can't be used again."""
    row = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(token), AuthToken.kind == kind))
    user = db.get(User, row.user_id) if row else None
    if not user or row.used_at or row.expires_at < utcnow():
        raise HTTPException(400, "This link is invalid or has expired.")
    row.used_at = utcnow()
    return user


@router.post("/auth/register", dependencies=[Depends(rate_limit("register", 8, 3600))])
def register(body: Register, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    user = User(email=body.email, name=body.name.strip(), password_hash=hash_pw(body.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "An account with this email already exists. Log in instead.") from None
    db.add(Workspace(owner_id=user.id, name="My workspace", is_default=True, brief={}))
    dev_token = _email_link(user, "verify_email", db, tasks)
    return {**_session(user, db), **({"dev_verify_token": dev_token} if dev_token else {})}


@router.post("/auth/login", dependencies=[Depends(rate_limit("login", 10, 300))])
def login(body: Login, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not check_pw(body.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    return _session(user, db)


@router.post("/auth/guest", dependencies=[Depends(rate_limit("guest", 10, 3600))])
def guest(db: Session = Depends(get_db)):
    """A ready-made account for looking around, deleted after a day. Only exists on demo installations."""
    if not settings.demo:
        raise HTTPException(404, "The live demo isn't available here")
    return _session(create_guest(db, DEFAULT_BRIEF), db)


@router.post("/auth/resend-verification", dependencies=[Depends(rate_limit("resend_verify", 3, 600))])
def resend_verification(tasks: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.email_verified:
        return {"ok": True, "already_verified": True}
    dev_token = _email_link(user, "verify_email", db, tasks)
    return {"ok": True, **({"dev_verify_token": dev_token} if dev_token else {})}


@router.post("/auth/verify-email")
def verify_email(body: VerifyEmailIn, db: Session = Depends(get_db)):
    _redeem(body.token, "verify_email", db).email_verified = True
    db.commit()
    return {"ok": True}


@router.post("/auth/forgot-password", dependencies=[Depends(rate_limit("forgot", 5, 900))])
def forgot_password(body: ForgotPasswordIn, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Answers the same way whether or not the account exists, so it can't be used to look people up."""
    user = db.scalar(select(User).where(User.email == body.email))
    dev_token = _email_link(user, "reset_password", db, tasks) if user else None
    return {"ok": True, **({"dev_reset_token": dev_token} if dev_token else {})}


@router.post("/auth/reset-password", dependencies=[Depends(rate_limit("reset", 10, 900))])
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    user = _redeem(body.token, "reset_password", db)
    user.password_hash = hash_pw(body.password)
    user.email_verified = True   # the link was opened from their inbox
    user.token_version += 1      # signs out every other session
    db.commit()
    return _session(user, db)


@router.post("/auth/logout-all")
def logout_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Sign out every other device. Returns a fresh token for this one."""
    user.token_version += 1
    db.commit()
    return {"token": token_for(user)}


@router.get("/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_out(user, db)


@router.patch("/me/settings")
def update_settings(body: SettingsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    changes = body.model_dump(exclude_none=True)
    user.name = changes.pop("name", user.name)
    user.settings = {**(user.settings or {}), **changes}
    db.commit()
    return user_out(user, db)


@router.post("/me/delete", dependencies=[Depends(rate_limit("delete_account", 5, 900))])
def delete_account(body: DeleteAccountIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Permanently delete the account and everything in it."""
    if not check_pw(body.password, user.password_hash):
        raise HTTPException(403, "That password is incorrect")
    if user.stripe_customer_id and user.plan != "free":
        raise HTTPException(409, "Cancel your subscription first, under Settings → Manage billing.")
    db.execute(delete(Usage).where(Usage.user_id == user.id))
    db.execute(delete(User).where(User.id == user.id))   # the database cascades to everything the user owns
    db.commit()
    return {"ok": True}
