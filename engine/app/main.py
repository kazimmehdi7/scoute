"""
Scoute API.  Run:  uvicorn app.main:app --port 8000
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, select

from . import jobs
from .api import router
from .config import settings
from .db import SessionLocal, engine
from .fetch import close_all
from .models import Opportunity

logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("scoute")

ENGINE_DIR = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    """Bring the database schema up to date."""
    cfg = Config(ENGINE_DIR / "alembic.ini")
    cfg.set_main_option("script_location", str(ENGINE_DIR / "migrations"))
    tables = inspect(engine).get_table_names()
    if "users" in tables and "alembic_version" not in tables:
        # Database from before migrations existed: mark the baseline as applied, then upgrade from there.
        command.stamp(cfg, ScriptDirectory.from_config(cfg).get_base())
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    run_migrations()
    jobs.submit("cleanup")
    with SessionLocal() as db:
        if db.scalar(select(Opportunity.id).where(Opportunity.origin == "feed").limit(1)) is None:
            logger.info("No product list yet, building it in the background")
            jobs.submit("feed")
    jobs.start()
    logger.info("Scoute API ready (demo=%s, database=%s)", settings.demo, engine.dialect.name)
    yield
    await close_all()


app = FastAPI(title="Scoute API", version="2.0", lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs", redoc_url=None,
              openapi_url=None if settings.is_production else "/openapi.json")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url] if settings.is_production
    else [settings.frontend_url, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
