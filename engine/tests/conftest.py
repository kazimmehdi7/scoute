"""Every test run uses its own throwaway database, demo data, and no outside services."""
import os
import tempfile

_dir = tempfile.TemporaryDirectory()
os.environ.setdefault("TEST_DATABASE_URL", f"sqlite:///{_dir.name}/test.db")
os.environ.update({
    "DATABASE_URL": os.environ["TEST_DATABASE_URL"], "SCOUTE_DEMO": "true", "ENVIRONMENT": "development",
    "JWT_SECRET": "test-secret-that-is-long-enough-for-hs256", "ADMIN_EMAILS": "boss@example.com",
    "OPENAI_API_KEY": "", "RESEND_API_KEY": "", "STRIPE_SECRET_KEY": "", "STRIPE_WEBHOOK_SECRET": "whsec_test",
    "STRIPE_PRICE_PRO": "price_pro", "STRIPE_PRICE_BUSINESS": "price_business",
    "PROXY_URL": "", "PROXY_URLS": "", "FRONTEND_URL": "http://localhost:3000",
})

import asyncio  # noqa: E402
import itertools  # noqa: E402

import bcrypt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import jobs, ratelimit, services  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.main import app, run_migrations  # noqa: E402
from app.models import User  # noqa: E402

_emails = itertools.count()
_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda: _gensalt(rounds=4)   # full-strength hashing would dominate the test time


@pytest.fixture(scope="session")
def database():
    run_migrations()
    asyncio.run(services.build_all_feeds())


@pytest.fixture
def client(database, monkeypatch):
    """The API without its worker threads: submitted jobs run immediately instead."""
    ratelimit.reset()
    monkeypatch.setattr(jobs, "submit", lambda kind, arg=None: _run(kind, arg))
    return TestClient(app)   # not entered as a context manager, so startup (workers) doesn't run


def _run(kind, arg):
    import threading
    thread = threading.Thread(target=lambda: asyncio.run(jobs._handle(kind, arg)))
    thread.start()
    thread.join()


class Account:
    def __init__(self, client: TestClient, plan: str):
        self.client, self.email, self.password = client, f"user{next(_emails)}@example.com", "correct horse battery"
        body = client.post("/api/auth/register", json={"email": self.email, "password": self.password}).json()
        self.verify_token, self.id = body["dev_verify_token"], body["user"]["id"]
        self.workspace = body["user"]["workspaces"][0]["id"]
        self.headers = {"Authorization": f"Bearer {body['token']}"}
        self.set(plan=plan)

    def set(self, **values):
        with SessionLocal() as db:
            user = db.get(User, self.id)
            for key, value in values.items():
                setattr(user, key, value)
            db.commit()

    def call(self, method: str, path: str, expect: int = 200, **json):
        r = self.client.request(method, f"/api{path}", headers=self.headers, json=json or None)
        assert r.status_code == expect, f"{method} {path} -> {r.status_code}: {r.text}"
        return r.json()

    def get(self, path: str, expect: int = 200):
        return self.call("GET", path, expect)

    def post(self, path: str, expect: int = 200, **json):
        return self.call("POST", path, expect, **json)


@pytest.fixture
def account(client):
    return lambda plan="free": Account(client, plan)
