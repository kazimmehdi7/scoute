"""All settings come from the environment or engine/.env. A missing optional key switches a feature off."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PLACEHOLDER_SECRETS = ("dev-secret-change-me", "change-me-to-a-long-random-string")


def _get(key: str, default: str = "") -> str:
    return (os.getenv(key) or default).strip()


def _bool(key: str, default: str = "false") -> bool:
    return _get(key, default).lower() in ("1", "true", "yes", "on")


def _list(key: str, default: str = "") -> tuple[str, ...]:
    return tuple(item.strip() for item in _get(key, default).split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    database_url: str = _get("DATABASE_URL", "sqlite:///./scoute.db")
    jwt_secret: str = _get("JWT_SECRET", PLACEHOLDER_SECRETS[0])
    frontend_url: str = _get("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    environment: str = _get("ENVIRONMENT", "development")
    demo: bool = _bool("SCOUTE_DEMO")
    log_level: str = _get("LOG_LEVEL", "INFO").upper()
    admin_emails: tuple[str, ...] = tuple(e.lower() for e in _list("ADMIN_EMAILS"))

    amazon_tag: str = _get("AMAZON_ASSOCIATE_TAG")
    proxy_url: str = _get("PROXY_URL")
    proxy_urls: tuple[str, ...] = _list("PROXY_URLS")
    ebay_client_id: str = _get("EBAY_CLIENT_ID")
    ebay_client_secret: str = _get("EBAY_CLIENT_SECRET")
    feed_categories: tuple[str, ...] = _list("FEED_CATEGORIES", "kitchen,home,pet,beauty,fitness,outdoor,office,baby")
    feed_hour_utc: int = int(_get("FEED_HOUR_UTC", "10"))

    openai_api_key: str = _get("OPENAI_API_KEY")
    ai_model: str = _get("EXTRACT_AI_MODEL", "gpt-4o-mini")
    ai_max_per_hour: int = int(_get("EXTRACT_AI_MAX_PER_HOUR", "60"))
    stripe_secret_key: str = _get("STRIPE_SECRET_KEY")
    stripe_webhook_secret: str = _get("STRIPE_WEBHOOK_SECRET")
    stripe_price_pro: str = _get("STRIPE_PRICE_PRO")
    stripe_price_business: str = _get("STRIPE_PRICE_BUSINESS")
    resend_api_key: str = _get("RESEND_API_KEY")
    alert_from_email: str = _get("ALERT_FROM_EMAIL", "alerts@example.com")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


settings = Settings()

if settings.is_production and (settings.jwt_secret in PLACEHOLDER_SECRETS or len(settings.jwt_secret) < 32):
    # A guessable secret lets anyone forge a login token for any account, so refuse to start.
    raise RuntimeError("ENVIRONMENT=production needs JWT_SECRET set to a random string of 32+ characters.")

PLANS = {
    "free":     {"searches_per_day": 5,   "feed_items": 3,   "watch_items": 0,   "sentinel_items": 0,
                 "workspaces": 1, "categories": 3, "full_detail": False, "reports": False},
    "pro":      {"searches_per_day": 100, "feed_items": 999, "watch_items": 25,  "sentinel_items": 10,
                 "workspaces": 1, "categories": 8, "full_detail": True,  "reports": False},
    "business": {"searches_per_day": 500, "feed_items": 999, "watch_items": 200, "sentinel_items": 100,
                 "workspaces": 5, "categories": 8, "full_detail": True,  "reports": True},
}
