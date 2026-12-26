"""
The one place that talks to the network.

browser_get(): real browser via Scrapling. Each profile owns one long-lived thread
with one browser session, because Playwright's sync API can't run inside an
asyncio loop and the async version breaks under uvicorn on Windows.
"""
from __future__ import annotations

import asyncio
import atexit
import itertools
import logging
import os
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx

from .config import settings

logger = logging.getLogger(__name__)

# Independent browser sessions per profile, used round-robin. Raise it together with PROXY_URLS:
# more parallel requests from one IP get blocked sooner.
FETCH_POOL_SIZE = max(1, int(os.getenv("FETCH_POOL_SIZE", "2")))


class BlockedError(Exception):
    """Site served a CAPTCHA / block page."""


PROFILES: dict[str, dict[str, Any]] = {
    "stealthy": {"session": "StealthySession", "fetcher": "StealthyFetcher",
                 "options": {"headless": True, "network_idle": True, "disable_resources": False}},
    "light":    {"session": "StealthySession", "fetcher": "StealthyFetcher",
                 "options": {"headless": True, "network_idle": False, "disable_resources": True}},
    "dynamic":  {"session": "DynamicSession", "fetcher": "DynamicFetcher",
                 "options": {"headless": True, "network_idle": True}, "fetch_options": {"wait": 4000}},
}
HEADERS = {"Accept-Language": "en-US,en;q=0.9"}


class _Worker:
    def __init__(self, profile: str, proxy: str | None = None, worker_idx: int = 0):
        self.spec = PROFILES[profile]
        self.profile = profile
        self.proxy = proxy
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"browser-{profile}-{worker_idx}")
        self.session = None
        self.no_session = False

    def _opts(self) -> dict[str, Any]:
        o = dict(self.spec["options"])
        if self.proxy:
            o["proxy"] = self.proxy
        return o

    def _open(self):
        try:
            import scrapling.fetchers as sf
            cls = getattr(sf, self.spec["session"])
            try:
                s = cls(**self._opts(), extra_headers=HEADERS)
            except TypeError:
                s = cls(**self._opts())
            s.__enter__()
            self.session = s
            logger.info("Browser session opened (%s)", self.profile)
        except Exception as e:
            logger.warning("No session for %s (%s); using one-shot mode", self.profile, e.__class__.__name__)
            self.no_session = True

    def _close(self):
        if self.session is not None:
            try:
                self.session.__exit__(None, None, None)
            except Exception:
                pass
            self.session = None

    def fetch_sync(self, url: str):
        fo = dict(self.spec.get("fetch_options", {}))
        if self.session is None and not self.no_session:
            self._open()
        if self.session is not None:
            try:
                try:
                    return self.session.fetch(url, **fo)
                except TypeError:
                    return self.session.fetch(url)
            except Exception as e:
                logger.warning("Session failed (%s); one-shot fetch", e.__class__.__name__)
                self._close()
        import scrapling.fetchers as sf
        fetcher = getattr(sf, self.spec["fetcher"])
        try:
            return fetcher.fetch(url, extra_headers=HEADERS, **self._opts(), **fo)
        except TypeError:
            return fetcher.fetch(url, headless=True)


_pools: dict[str, list[_Worker]] = {}
_rr: dict[str, itertools.count] = defaultdict(itertools.count)
_pools_lock = threading.Lock()


def _pool_for(profile: str) -> list[_Worker]:
    if profile not in _pools:
        with _pools_lock:
            if profile not in _pools:  # re-check inside the lock
                proxies = settings.proxy_urls or ([settings.proxy_url] if settings.proxy_url else [None])
                _pools[profile] = [_Worker(profile, proxies[i % len(proxies)], i) for i in range(FETCH_POOL_SIZE)]
    return _pools[profile]


def _pick_worker(profile: str) -> _Worker:
    pool = _pool_for(profile)
    idx = next(_rr[profile]) % len(pool)
    return pool[idx]


def _all_workers() -> list[_Worker]:
    return [w for pool in _pools.values() for w in pool]


@atexit.register
def _shutdown():
    for w in _all_workers():
        try:
            w.pool.submit(w._close).result(timeout=10)
        except Exception:
            pass


async def close_all():
    """Close every browser session cleanly, before the program exits.
    Without this the browser driver can still be mid-request when Python quits (EPIPE on exit)."""
    loop = asyncio.get_running_loop()
    for w in _all_workers():
        try:
            await asyncio.wait_for(loop.run_in_executor(w.pool, w._close), timeout=15)
        except Exception as e:
            logger.warning("Closing %s: %s", w.profile, e.__class__.__name__)
        w.pool.shutdown(wait=False)
    _pools.clear()


async def browser_get(url: str, profile: str = "stealthy", retries: int = 2):
    last: Exception | None = None
    for attempt in range(1, retries + 1):
        worker = _pick_worker(profile)
        try:
            started = time.monotonic()
            page = await asyncio.get_running_loop().run_in_executor(worker.pool, worker.fetch_sync, url)
            logger.info("%s %s %.1fs %s", profile, getattr(page, "status", "?"), time.monotonic() - started, url[:90])
            return page
        except Exception as e:
            last = e
            logger.warning("Attempt %d failed: %s: %s", attempt, e.__class__.__name__, str(e)[:120])
            if attempt < retries:
                await asyncio.sleep(2 * attempt)
    raise last or RuntimeError("browser_get failed")


async def http(method: str, url: str, **kw) -> httpx.Response:
    opts: dict[str, Any] = {"timeout": kw.pop("timeout", 20.0), "follow_redirects": True}
    if settings.proxy_url:
        opts["proxy"] = settings.proxy_url
    async with httpx.AsyncClient(**opts) as c:
        return await c.request(method, url, **kw)


def page_html(page: Any) -> str:
    for attr in ("html_content", "body", "content"):
        v = getattr(page, attr, None)
        if v is None or callable(v):
            continue
        if isinstance(v, (bytes, bytearray)):
            v = v.decode("utf-8", "ignore")
        if str(v).strip():
            return str(v)
    return ""


def dump_page(name: str, page: Any, note: str = ""):
    """Save a page that parsed to nothing, so selectors can be fixed from real HTML."""
    try:
        os.makedirs("debug", exist_ok=True)
        path = os.path.join("debug", f"{name}_last.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(page_html(page))
        logger.info("Saved %s %s", path, note)
    except OSError:
        pass


def looks_blocked(page: Any, extra: tuple = ()) -> bool:
    try:
        title = (page.css("title::text").get() or "").lower()
    except Exception:
        title = ""
    html = page_html(page)[:20000].lower()
    marks = ("robot check", "captcha", "sorry, we just need", "enter the characters", "unusual traffic") + tuple(extra)
    return getattr(page, "status", 200) in (403, 429, 503) or any(m in title or m in html for m in marks)
