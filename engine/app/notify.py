"""Transactional email through Resend. Without RESEND_API_KEY nothing is sent."""
from __future__ import annotations

import logging

import httpx

from .config import settings

logger = logging.getLogger(__name__)


def email_enabled() -> bool:
    return bool(settings.resend_api_key)


async def send_email(to: str, subject: str, text: str) -> bool:
    if not email_enabled():
        return False
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.post("https://api.resend.com/emails",
                                  headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                                  json={"from": settings.alert_from_email, "to": [to], "subject": subject, "text": text})
        if r.is_success:
            return True
        logger.error("Email %r was rejected: HTTP %s", subject, r.status_code)
    except httpx.HTTPError as e:
        logger.error("Email %r failed: %s", subject, e.__class__.__name__)
    return False


async def send_alert_email(to: str, subject: str, body: str, page: str = "watchlist") -> bool:
    return await send_email(to, subject, f"{body}\n\nOpen Scoute: {settings.frontend_url}/{page}")
