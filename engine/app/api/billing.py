"""Stripe subscriptions: checkout, the customer portal, and the webhook that keeps plans in sync."""
from __future__ import annotations

import json
import logging

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import current_user
from ..config import settings
from ..db import SessionLocal, get_db
from ..models import User
from ..services.guest import is_guest
from .schemas import CheckoutIn

router = APIRouter()
logger = logging.getLogger(__name__)

PRICE_FOR = {"pro": settings.stripe_price_pro, "business": settings.stripe_price_business}
ACTIVE = ("active", "trialing", "past_due")   # past_due: Stripe is still retrying the card


def _require_billing() -> None:
    if not settings.stripe_secret_key:
        raise HTTPException(503, "Billing isn't set up yet")
    stripe.api_key = settings.stripe_secret_key


def _portal_url(user: User) -> str:
    return stripe.billing_portal.Session.create(customer=user.stripe_customer_id,
                                                return_url=f"{settings.frontend_url}/settings").url


@router.post("/billing/checkout")
def checkout(body: CheckoutIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if is_guest(user):
        raise HTTPException(400, "Create an account to choose a plan. This demo account already includes every feature.")
    if not settings.stripe_secret_key and not settings.is_production:
        user.plan = body.plan   # development without Stripe: switch instantly to try the features
        db.commit()
        return {"url": None, "dev_switched": True, "plan": user.plan}
    _require_billing()
    if user.stripe_customer_id and user.plan != "free":
        return {"url": _portal_url(user)}   # change the existing subscription; a second checkout would bill twice
    customer = {"customer": user.stripe_customer_id} if user.stripe_customer_id else {"customer_email": user.email}
    session = stripe.checkout.Session.create(
        mode="subscription", line_items=[{"price": PRICE_FOR[body.plan], "quantity": 1}],
        client_reference_id=user.id, subscription_data={"metadata": {"user_id": user.id}},
        success_url=f"{settings.frontend_url}/settings?upgraded=1", cancel_url=f"{settings.frontend_url}/pricing",
        **customer)
    return {"url": session.url}


@router.post("/billing/portal")
def portal(user: User = Depends(current_user)):
    """Where customers change plan, update their card, see invoices and cancel."""
    _require_billing()
    if not user.stripe_customer_id:
        raise HTTPException(400, "You don't have a subscription yet")
    return {"url": _portal_url(user)}


def _find_user(obj: dict, db: Session) -> User | None:
    user_id = obj.get("client_reference_id") or (obj.get("metadata") or {}).get("user_id")
    if user_id:
        return db.get(User, user_id)
    return db.scalar(select(User).where(User.stripe_customer_id == obj["customer"])) if obj.get("customer") else None


def apply_event(kind: str, obj: dict, db: Session) -> None:
    """The subscription is the source of truth for the plan. Safe to receive twice or out of order with checkout."""
    if kind not in ("checkout.session.completed", "customer.subscription.created", "customer.subscription.updated",
                    "customer.subscription.deleted"):
        return
    user = _find_user(obj, db)
    if not user:
        logger.warning("Stripe %s has no matching account", kind)
        return
    user.stripe_customer_id = obj.get("customer") or user.stripe_customer_id
    if kind.startswith("customer.subscription"):
        price = obj["items"]["data"][0]["price"]["id"]
        plan = next((name for name, price_id in PRICE_FOR.items() if price_id and price_id == price), None)
        if obj["status"] not in ACTIVE:
            user.plan = "free"
        elif plan:
            user.plan = plan
        else:
            logger.error("Stripe price %s isn't in STRIPE_PRICE_PRO / STRIPE_PRICE_BUSINESS", price)
    db.commit()


def _apply(event: dict) -> None:
    with SessionLocal() as db:
        apply_event(event["type"], event["data"]["object"], db)


@router.post("/billing/webhook")
async def webhook(request: Request):
    _require_billing()
    payload = await request.body()
    try:
        stripe.WebhookSignature.verify_header(payload.decode(), request.headers.get("stripe-signature", ""),
                                              settings.stripe_webhook_secret, stripe.Webhook.DEFAULT_TOLERANCE)
    except (ValueError, stripe.SignatureVerificationError):
        raise HTTPException(400, "Invalid signature") from None
    await run_in_threadpool(_apply, json.loads(payload))
    return {"ok": True}
