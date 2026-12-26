"""
One-click demo accounts (demo mode only): a temporary Business account with tracked products, two weeks of
history and alerts already in place, so a visitor sees a working product instead of empty screens.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..auth import hash_pw, new_token
from ..clock import utc_today, utcnow
from ..engine import sentinel
from ..models import DEFAULT_USER_SETTINGS, SentinelProduct, User, WatchItem, Workspace
from ..sources import demo
from .feed import feed_for
from .monitoring import summarize, tracked_inputs, update_sentinel, update_watch

EMAIL_DOMAIN = "@guest.scoute.invalid"   # .invalid can never receive mail
LIFETIME = timedelta(hours=24)
HISTORY_DAYS = 14
WATCHED, ADVERTISED = 4, 3
# What each guest product "really" pays for ads, as a share of what it can afford: one healthy, one tight, one losing
CPA_SHARES = (0.55, 1.15, 2.2)


def is_guest(user: User) -> bool:
    return user.email.endswith(EMAIL_DOMAIN)


def create_guest(db: Session, brief: dict) -> User:
    secret, _ = new_token()   # nobody ever learns the password: the session token is the only way in
    user = User(email=f"{secret[:20].lower()}{EMAIL_DOMAIN}", name="Guest", plan="business",
                password_hash=hash_pw(secret[:40]), settings={**DEFAULT_USER_SETTINGS, "alert_email": False})
    db.add(user)
    db.flush()
    workspace = Workspace(owner_id=user.id, name="Demo store", is_default=True, brief=brief)
    client = Workspace(owner_id=user.id, name="Northwind Goods", client_name="Northwind Goods",
                       brief={**brief, "categories": ["fitness", "outdoor"]})
    db.add_all([workspace, client])
    db.flush()

    products = [(row, data) for row, data in feed_for(db, brief, user.settings) if data["inputs"]]
    for row, data in products[:WATCHED]:
        _watch(db, workspace.id, row, tracked_inputs(data, data["inputs"]))
    for (row, data), share in zip(products[:ADVERTISED], CPA_SHARES, strict=False):
        inputs = tracked_inputs(data, data["inputs"])
        cpa = round(sentinel.health(inputs)["max_cpa"] * share, 2)
        product = SentinelProduct(workspace_id=workspace.id, opportunity_id=row.id, title=row.title, asin=row.asin,
                                  sku=f"SKU-{row.asin[-6:]}", reported_cpa=cpa, threat_level="STABLE")
        for day, past in _past_inputs(row.asin, inputs):
            update_sentinel(product, past, day)
        db.add(product)
    db.commit()
    return user


def _past_inputs(asin: str, inputs: dict):
    """(day, inputs at that day's demo prices) for the last two weeks, ending today."""
    base = inputs["tracking"]
    for days_ago in range(HISTORY_DAYS - 1, -1, -1):
        day = utc_today() - timedelta(days=days_ago)
        sell, supplier = demo.drift(asin, base["sell_base"], base["supplier_base"], day)
        yield day, {**inputs, "sell": sell, "supplier": supplier}


def _watch(db: Session, workspace_id: str, row, inputs: dict) -> None:
    item = WatchItem(workspace_id=workspace_id, opportunity_id=row.id, title=row.title, asin=row.asin,
                     inputs=inputs, last_result=summarize(inputs), history=[])
    db.add(item)
    db.flush()
    for day, past in _past_inputs(row.asin, inputs):
        alert = update_watch(item, past, day)
        if alert:
            alert.created_at = min(utcnow(), datetime.combine(day, time(10)))
            alert.read = day < utc_today() - timedelta(days=2)
            db.add(alert)


def delete_expired_guests(db: Session) -> None:
    db.execute(delete(User).where(User.email.endswith(EMAIL_DOMAIN), User.created_at < utcnow() - LIFETIME))
