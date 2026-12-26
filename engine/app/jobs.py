"""
Background workers. Each worker is a thread with its own asyncio loop, reading from one of two queues:
  - "interactive": user searches. Never waits behind the daily feed.
  - "batch":       feed builds, price checks and cleanup (slow, minutes).

Every minute a batch worker checks whether today's run is due (from FEED_HOUR_UTC on). Batch jobs take an
advisory lock first, so several app instances never do the same job at the same time (see dlock.py).
"""
from __future__ import annotations

import asyncio
import logging
import os
import queue
import threading

from sqlalchemy import select

from . import services
from .clock import utc_today, utcnow
from .config import settings
from .db import SessionLocal
from .dlock import LOCK_KEYS, advisory_lock
from .models import FeedRun

logger = logging.getLogger(__name__)

WORKERS = {"interactive": max(1, int(os.getenv("INTERACTIVE_WORKERS", "3"))),
           "batch": max(1, int(os.getenv("BATCH_WORKERS", "1")))}
BATCH_JOBS = tuple(LOCK_KEYS)

_queues: dict[str, queue.Queue] = {name: queue.Queue() for name in WORKERS}
_active = dict.fromkeys(WORKERS, 0)
_lock = threading.Lock()
_last_daily = None


def submit(kind: str, arg: str | None = None) -> None:
    _queues["interactive" if kind == "search" else "batch"].put((kind, arg))


def _daily_due() -> bool:
    """True once per day. Looks at recorded feed runs, so a restart neither repeats nor skips the day."""
    now = utcnow()
    if now.hour < settings.feed_hour_utc or _last_daily == now.date():
        return False
    due_at = now.replace(hour=settings.feed_hour_utc, minute=0, second=0, microsecond=0)
    with SessionLocal() as db:
        return db.scalar(select(FeedRun.id).where(FeedRun.started_at >= due_at).limit(1)) is None


def _submit_daily_if_due() -> None:
    global _last_daily
    with _lock:
        if _daily_due():
            submit("daily")
            _last_daily = utc_today()


async def _handle(kind: str, arg: str | None) -> None:
    if kind == "search":
        await services.run_search(arg)
        return
    with advisory_lock(LOCK_KEYS[kind]) as acquired:
        if not acquired:
            logger.info("%s: another instance is already on it, skipping", kind)
        elif kind == "feed":
            await services.build_all_feeds()
        elif kind == "watch":
            await services.recalc_watch(arg)
        elif kind == "sentinel":
            await services.recalc_sentinel(arg)
        elif kind == "cleanup":
            services.cleanup()
        elif kind == "daily":
            await services.build_all_feeds()
            await services.recalc_watch()
            await services.recalc_sentinel()
            services.cleanup()


def _worker(name: str) -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    while True:
        try:
            if name == "batch":
                _submit_daily_if_due()
            kind, arg = _queues[name].get(timeout=60)
        except queue.Empty:
            continue
        except Exception:
            logger.exception("Daily schedule check failed")
            threading.Event().wait(60)
            continue
        with _lock:
            _active[name] += 1
        try:
            loop.run_until_complete(_handle(kind, arg))
        except Exception:
            logger.exception("Job %s failed", kind)
        finally:
            with _lock:
                _active[name] -= 1


def start() -> None:
    for name, count in WORKERS.items():
        for i in range(count):
            threading.Thread(target=_worker, args=(name,), name=f"scoute-{name}-{i}", daemon=True).start()


def status() -> dict:
    with _lock:
        running = {name: count > 0 for name, count in _active.items()}
    return {"queued": {name: q.qsize() for name, q in _queues.items()}, "running": running}
