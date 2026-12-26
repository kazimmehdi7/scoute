"""One definition of "now" and "today". Timestamps are stored as naive UTC."""
from __future__ import annotations

from datetime import UTC, date, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def utc_today() -> date:
    return utcnow().date()
