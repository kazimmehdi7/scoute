"""
Makes sure a background job runs once even when several app instances share one database.
Uses Postgres advisory locks. On SQLite, which only supports a single instance, it does nothing.
"""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import text

from .config import settings
from .db import engine


@contextmanager
def advisory_lock(key: int):
    """Try to take a Postgres session advisory lock. Yields True if acquired (caller should
    proceed) or False if another instance already holds it (caller should skip this run —
    it means a sibling instance is doing this exact job right now)."""
    if not settings.database_url.startswith("postgres"):
        yield True
        return
    # Autocommit: otherwise the connection would sit in an open transaction for the whole job.
    conn = engine.connect().execution_options(isolation_level="AUTOCOMMIT")
    got = False
    try:
        got = bool(conn.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": key}).scalar())
        yield got
    finally:
        if got:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})
        conn.close()


# Fixed, distinct keys per coordinated job kind — must stay stable across deploys (an
# instance on an old key and one on a new key would no longer see each other's lock).
LOCK_KEYS = {"feed": 911_004, "watch": 911_002, "sentinel": 911_003, "daily": 911_001,
             "cleanup": 911_005}
