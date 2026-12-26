"""The API end to end on demo data: accounts, plan limits, personalised numbers, tracking, billing."""
import asyncio
import hashlib
import hmac
import json
import time
from datetime import timedelta

import pytest

from app import services
from app.api import billing
from app.clock import utcnow
from app.config import settings
from app.db import SessionLocal
from app.engine import duty
from app.models import Opportunity, SearchJob, SentinelProduct, Usage, User, WatchItem
from app.services import monitoring


# ---------------------------------------------------------------- accounts
def test_register_login_and_duplicate_email(client, account):
    a = account()
    assert a.get("/me")["plan"] == "free"
    login = client.post("/api/auth/login", json={"email": a.email.upper(), "password": a.password})
    assert login.status_code == 200
    assert client.post("/api/auth/login", json={"email": a.email, "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/register", json={"email": a.email, "password": a.password}).status_code == 409


@pytest.mark.parametrize("body", [
    {"email": "not-an-email", "password": "long enough"}, {"email": "a@example.com", "password": "short"},
    {"email": "a@example.com", "password": "x" * 73}])
def test_register_rejects_bad_input(client, body):
    assert client.post("/api/auth/register", json=body).status_code == 422


def test_email_verification_link_works_once(client, account):
    a = account()
    assert client.post("/api/auth/verify-email", json={"token": a.verify_token}).status_code == 200
    assert a.get("/me")["email_verified"] is True
    assert client.post("/api/auth/verify-email", json={"token": a.verify_token}).status_code == 400


def test_password_reset_signs_out_other_sessions(client, account):
    a = account()
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.json() == {"ok": True}
    token = client.post("/api/auth/forgot-password", json={"email": a.email}).json()["dev_reset_token"]
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "a new password"}).status_code == 200
    a.get("/me", expect=401)
    assert client.post("/api/auth/login", json={"email": a.email, "password": "a new password"}).status_code == 200


def test_login_is_rate_limited(client):
    codes = [client.post("/api/auth/login", json={"email": "x@example.com", "password": "x"}).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]


def test_delete_account_removes_everything(client, account):
    a = account("pro")
    a.post("/search", query="baking mat")
    a.post("/watchlist", opportunity_id=a.get("/feed")["items"][0]["id"])
    a.post("/me/delete", expect=403, password="wrong")
    a.post("/me/delete", password=a.password)
    a.get("/me", expect=401)
    with SessionLocal() as db:
        assert db.query(WatchItem).filter_by(workspace_id=a.workspace).count() == 0
        assert db.query(Usage).filter_by(user_id=a.id).count() == db.query(SearchJob).filter_by(user_id=a.id).count() == 0


def test_accounts_cannot_touch_each_other(account):
    owner, stranger = account("business"), account("business")
    oid = owner.get("/feed")["items"][0]["id"]
    watch, sentinel = owner.post("/watchlist", opportunity_id=oid)["id"], owner.post("/sentinel", opportunity_id=oid)["id"]
    stranger.get(f"/watchlist?workspace_id={owner.workspace}", expect=404)
    stranger.get(f"/workspaces/{owner.workspace}/report", expect=404)
    stranger.call("DELETE", f"/watchlist/{watch}", expect=404)
    stranger.call("PATCH", f"/sentinel/{sentinel}", expect=404, reported_cpa=1)
    stranger.call("DELETE", f"/sentinel/{sentinel}", expect=404)


def test_admin_endpoints_need_a_verified_admin(client, account):
    account("business").get("/admin/status", expect=404)
    body = client.post("/api/auth/register", json={"email": "boss@example.com", "password": "correct horse"}).json()
    headers = {"Authorization": f"Bearer {body['token']}"}
    assert client.get("/api/admin/status", headers=headers).status_code == 404   # not verified yet
    client.post("/api/auth/verify-email", json={"token": body["dev_verify_token"]})
    assert client.get("/api/admin/status", headers=headers).json()["feed_runs"]


# ---------------------------------------------------------------- feed and personalised numbers
def test_free_plan_unlocks_exactly_the_top_items_in_list_and_detail(account):
    a = account()
    a.call("PUT", f"/workspaces/{a.workspace}/brief", categories=["pet", "beauty", "fitness"])
    items = a.get("/feed")["items"]
    assert [i["locked"] for i in items] == [False] * 3 + [True] * (len(items) - 3) and len(items) > 3
    for item in items:
        detail = a.get(f"/opportunities/{item['id']}")
        assert detail["locked"] == item["locked"]
        assert (detail["failure"] is None) == item["locked"]
        assert detail["profit"]["net"] == item["net"]


def test_own_costs_and_brief_change_the_numbers(account):
    a = account("pro")
    before = {i["id"]: i for i in a.get("/feed")["items"]}
    a.call("PATCH", "/me/settings", ad_cost_pct=0.10)
    after = {i["id"]: i for i in a.get("/feed")["items"]}
    shared = before.keys() & after.keys()
    assert shared and all(after[i]["net"] > before[i]["net"] for i in shared)

    a.call("PUT", f"/workspaces/{a.workspace}/brief", categories=["pet"], channel="amazon", market="EU")
    item = a.get("/feed")["items"][0]
    detail = a.get(f"/opportunities/{item['id']}")
    assert (detail["market"], detail["inputs"]["channel"], detail["duty"]["mode"]) == ("EU", "amazon", "flat")


def test_brief_is_limited_by_plan_and_validated(account):
    a = account()
    ws = a.call("PUT", f"/workspaces/{a.workspace}/brief", categories=["pet", "home", "baby", "office", "nonsense"])
    assert ws["brief"]["categories"] == ["pet", "home", "baby"]
    a.call("PUT", f"/workspaces/{a.workspace}/brief", expect=400, categories=["nonsense"])
    a.call("PUT", f"/workspaces/{a.workspace}/brief", expect=422, categories=["pet"], market="MARS")


def test_recalc_uses_overrides_and_rejects_nonsense(account):
    free, a = account(), account("pro")
    oid = a.get("/feed")["items"][0]["id"]
    free.post(f"/opportunities/{oid}/recalc", expect=403, overrides={"supplier": 1})
    base = a.get(f"/opportunities/{oid}")
    result = a.post(f"/opportunities/{oid}/recalc", overrides={"supplier": base["inputs"]["supplier"] + 1})
    assert result["profit"]["net"] < base["profit"]["net"]
    a.post(f"/opportunities/{oid}/recalc", expect=400, overrides={"supplier": "abc"})
    a.post(f"/opportunities/{oid}/recalc", expect=400, overrides={"sell": 0})
    a.post(f"/opportunities/{oid}/recalc", expect=422, overrides={"supplier": -5})


def test_product_without_supplier_can_be_calculated_and_watched(account):
    a = account("pro")
    with SessionLocal() as db:
        source = db.query(Opportunity).filter_by(origin="feed").first()
        data = {**source.data, "action": "NO_MATCH", "supplier": None, "cost_basis": None, "inputs": None,
                "profit": None, "profit_alt": None, "failure": None}
        row = Opportunity(origin="search", category=source.category, title=source.title, action="NO_MATCH", asin=source.asin,
                          sell_price=source.sell_price, data=data)
        db.add(row)
        db.commit()
        oid = row.id
    a.post("/watchlist", expect=400, opportunity_id=oid)
    a.post(f"/opportunities/{oid}/recalc", expect=400, overrides={})
    calc = a.post(f"/opportunities/{oid}/recalc", overrides={"supplier": 3, "ship": 2})
    assert calc["inputs"]["supplier"] == 3
    a.post("/watchlist", opportunity_id=oid, overrides=calc["inputs"])
    assert a.get("/watchlist")[0]["last"]["net"] == calc["profit"]["net"]


# ---------------------------------------------------------------- search
def test_search_returns_analysed_products_and_counts_usage(account):
    a = account()
    started = a.post("/search", query="silicone baking mat")
    assert started["remaining_today"] == 4
    result = a.get(f"/search/{started['job_id']}")
    assert result["status"] == "done" and result["items"]
    assert not any(i["locked"] for i in result["items"])
    account().get(f"/search/{started['job_id']}", expect=404)
    for _ in range(4):
        a.post("/search", query="mat")
    a.post("/search", expect=429, query="mat")


def test_affiliate_search_shows_commission_not_dropship_profit(account):
    a = account()
    items = a.get(f"/search/{a.post('/search', query='yoga mat', mode='affiliate')['job_id']}")["items"]
    yoga = next(i for i in items if i["title"].startswith("Yoga"))
    assert (yoga["action"], yoga["net"], yoga["commission"]) == ("AFFILIATE", None, 0.81)   # 3% of $26.99


def test_failed_search_is_refunded(account, monkeypatch):
    async def broken(query):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr("app.services.search._find", broken)
    a = account()
    result = a.get(f"/search/{a.post('/search', query='mat')['job_id']}")
    assert result["status"] == "failed" and "secret" not in result["error"]
    with SessionLocal() as db:
        assert db.query(Usage).filter_by(user_id=a.id).one().searches == 0


# ---------------------------------------------------------------- watchlist, alerts, sentinel
def _watch(a, **inputs) -> WatchItem:
    """Track a product, then change what we stored so the next check sees a difference."""
    wid = a.post("/watchlist", opportunity_id=a.get("/feed")["items"][0]["id"])["id"]
    with SessionLocal() as db:
        item = db.get(WatchItem, wid)
        item.inputs = {**item.inputs, **inputs}
        db.commit()
        return item


def test_watch_limits_by_plan(account):
    a = account()
    oid = a.get("/feed")["items"][0]["id"]
    a.post("/watchlist", expect=403, opportunity_id=oid)
    a.set(plan="pro")
    a.post("/watchlist", opportunity_id=oid)
    assert a.post("/watchlist", opportunity_id=oid)["already"]


def test_price_drop_creates_one_alert_and_emails_only_verified_owners(account, monkeypatch):
    sent = []

    async def fake_send(to, title, body, page):
        sent.append(to)
    monkeypatch.setattr(monitoring, "send_alert_email", fake_send)
    monkeypatch.setattr("app.sources.demo.drift", lambda asin, sell, cost, day: (round(sell * 0.4, 2), cost))
    unverified, verified = account("pro"), account("pro")
    verified.set(email_verified=True)
    for a in (unverified, verified):
        a.post("/watchlist", opportunity_id=a.get("/feed")["items"][0]["id"])
        a.post(f"/watchlist/refresh?workspace_id={a.workspace}")
        a.post(f"/watchlist/refresh?workspace_id={a.workspace}")
        alerts = a.get("/alerts")
        assert [x["kind"] for x in alerts] == ["destroyed"]
        assert len(a.get("/watchlist")[0]["history"]) == 1   # one point per day
    assert sent == [verified.email]


def test_slow_slide_still_alerts(account, monkeypatch):
    a = account("pro")
    a.post("/watchlist", opportunity_id=a.get("/feed")["items"][0]["id"])
    for factor in (0.96, 0.92, 0.88, 0.84, 0.80, 0.76):   # no single step loses 25%, together they do
        monkeypatch.setattr("app.sources.demo.drift", lambda asin, sell, cost, day, f=factor: (round(sell * f, 2), cost))
        asyncio.run(services.recalc_watch(a.workspace))
    assert "weakened" in {x["kind"] for x in a.get("/alerts")}


def test_own_supplier_price_is_never_overwritten(account):
    a = account("pro")
    oid = a.get("/feed")["items"][0]["id"]
    inputs = {**a.get(f"/opportunities/{oid}")["inputs"], "supplier": 1.23}
    a.post("/watchlist", opportunity_id=oid, overrides=inputs)
    asyncio.run(services.recalc_watch(a.workspace))
    assert a.get("/watchlist")[0]["last"]["supplier"] == 1.23


def test_tariff_change_alerts(account, monkeypatch):
    a = account("pro")
    item = _watch(a)
    real = duty.estimate
    monkeypatch.setattr(duty, "estimate", lambda *args, **kw: {**real(*args, **kw), "rate": item.inputs["duty_rate"] + 0.10})
    asyncio.run(services.recalc_watch(a.workspace))
    alert = a.get("/alerts")[0]
    assert alert["kind"] == "tariff" and "duty rate" in alert["body"]


def test_live_supplier_price_keeps_pack_scaling(account, monkeypatch):
    """The listing sells 4 units and we need 2: a $8 listing price is a $4 cost, today and tomorrow."""
    a = account("pro")
    base = _watch(a).inputs
    url = "https://www.aliexpress.com/item/1.html"
    tracking = {**base["tracking"], "supplier_url": url, "supplier_factor": 0.5}
    item = WatchItem(asin="B000000001", title="Mat", inputs={**base, "supplier": 4.0, "tracking": tracking})
    monkeypatch.setattr(monitoring, "_is_demo", lambda _: False)
    refreshed = monitoring._refresh(item, monitoring.Market({"B000000001": None}, {url: 8.0}))
    assert refreshed["supplier"] == 4.0 and refreshed["sell"] == base["sell"]


def test_sentinel_uses_reported_cpa(account):
    a = account("pro")
    sid = a.post("/sentinel", opportunity_id=a.get("/feed")["items"][0]["id"])["id"]
    before = a.get("/sentinel")["items"][0]
    assert before["health"]["cpa_reported"] is False
    after = a.call("PATCH", f"/sentinel/{sid}", reported_cpa=before["sell"])
    assert after["health"]["threat_level"] == "CRITICAL"
    listing = a.get("/sentinel")
    assert listing["kpis"] == {"monitored": 1, "critical": 1, "warning": 0, "using_real_cpa": 1}
    a.post("/sentinel/refresh")
    a.call("DELETE", f"/sentinel/{sid}")
    assert a.get("/sentinel")["items"] == []


# ---------------------------------------------------------------- workspaces and reports
def test_client_workspaces_and_report(account):
    pro, agency = account("pro"), account("business")
    pro.post("/workspaces", expect=403, name="Client")
    pro.get(f"/workspaces/{pro.workspace}/report", expect=403)
    agency.post("/workspaces", expect=422, name="Client", logo_url="javascript:alert(1)")
    ws = agency.post("/workspaces", name="Client", client_name="Acme")
    report = agency.get(f"/workspaces/{ws['id']}/report")
    assert report["workspace"]["client_name"] == "Acme" and report["opportunities"]
    agency.call("DELETE", f"/workspaces/{ws['id']}")
    agency.call("DELETE", f"/workspaces/{agency.workspace}", expect=400)


# ---------------------------------------------------------------- billing
def _subscription(user_id, price="price_pro", status="active"):
    return {"customer": f"cus_{user_id}", "status": status, "metadata": {"user_id": user_id},
            "items": {"data": [{"price": {"id": price}}]}}


def test_subscription_events_keep_the_plan_in_sync(account):
    a = account()

    def plan_after(kind, obj):
        with SessionLocal() as db:
            billing.apply_event(kind, obj, db)
        return a.get("/me")["plan"]
    assert plan_after("customer.subscription.created", _subscription(a.id)) == "pro"
    assert plan_after("checkout.session.completed", {"client_reference_id": a.id, "customer": f"cus_{a.id}"}) == "pro"
    assert plan_after("customer.subscription.updated", _subscription(a.id, "price_business")) == "business"
    assert plan_after("customer.subscription.updated", _subscription(a.id, "price_unknown")) == "business"
    a.post("/me/delete", expect=409, password=a.password)   # still subscribed
    assert plan_after("customer.subscription.updated", _subscription(a.id, status="unpaid")) == "free"


def test_webhook_checks_the_signature(client, account, monkeypatch):
    monkeypatch.setattr(billing, "settings", _with_stripe())
    a = account()
    payload = json.dumps({"type": "customer.subscription.created", "data": {"object": _subscription(a.id)}})
    stamp = int(time.time())
    good = hmac.new(b"whsec_test", f"{stamp}.{payload}".encode(), hashlib.sha256).hexdigest()
    assert client.post("/api/billing/webhook", content=payload,
                       headers={"stripe-signature": f"t={stamp},v1={'0' * 64}"}).status_code == 400
    assert a.get("/me")["plan"] == "free"
    assert client.post("/api/billing/webhook", content=payload,
                       headers={"stripe-signature": f"t={stamp},v1={good}"}).status_code == 200
    assert a.get("/me")["plan"] == "pro"


def _with_stripe():
    from dataclasses import replace
    return replace(settings, stripe_secret_key="sk_test_x")


def test_subscriber_is_sent_to_the_portal_instead_of_paying_twice(account, monkeypatch):
    monkeypatch.setattr(billing, "settings", _with_stripe())
    monkeypatch.setattr(billing, "_portal_url", lambda user: "https://portal")
    a = account()
    a.set(plan="pro", stripe_customer_id="cus_1")
    assert a.post("/billing/checkout", plan="business") == {"url": "https://portal"}


# ---------------------------------------------------------------- housekeeping
def test_cleanup_keeps_tracked_products_and_fails_stuck_searches(account):
    a = account("pro")
    old = utcnow() - timedelta(days=60)
    with SessionLocal() as db:
        data = db.query(Opportunity).first().data
        rows = [Opportunity(origin="search", category="pet", title="Old", action="SKIP", data=data, feed_date=old.date())
                for _ in range(2)]
        db.add_all(rows)
        job = SearchJob(user_id=a.id, query="x", status="running", created_at=utcnow() - timedelta(hours=1))
        db.add(job)
        db.flush()
        db.add(SentinelProduct(workspace_id=a.workspace, opportunity_id=rows[0].id, title="Old", asin="X", inputs={}))
        db.commit()
        kept, gone, job_id = rows[0].id, rows[1].id, job.id
    services.cleanup()
    with SessionLocal() as db:
        assert db.get(Opportunity, kept) and not db.get(Opportunity, gone)
        assert db.get(SearchJob, job_id).status == "failed"
        db.query(SentinelProduct).filter_by(opportunity_id=kept).delete()
        db.commit()


def test_health_and_meta(client):
    assert client.get("/api/health").json() == {"ok": True}
    assert "shopify" in client.get("/api/meta").json()["channels"]


# ---------------------------------------------------------------- demo visitors and the public calculator
def _guest(client) -> tuple[dict, dict]:
    body = client.post("/api/auth/guest").json()
    return body["user"], {"Authorization": f"Bearer {body['token']}"}


def test_guest_account_starts_with_a_working_store(client):
    user, headers = _guest(client)
    assert user["guest"] and user["plan"] == "business" and len(user["workspaces"]) == 2
    watched = client.get("/api/watchlist", headers=headers).json()
    assert len(watched) == 4 and all(len(w["history"]) == 14 for w in watched)
    sentinel = client.get("/api/sentinel", headers=headers).json()
    assert sentinel["kpis"]["using_real_cpa"] == 3
    assert sentinel["items"][0]["health"]["threat_level"] == "CRITICAL"
    assert client.get("/api/alerts", headers=headers).json()
    assert client.post("/api/billing/checkout", headers=headers, json={"plan": "pro"}).status_code == 400


def test_guests_only_exist_in_demo_mode_and_expire(client, account, monkeypatch):
    user, headers = _guest(client)
    member = account()
    member.set(created_at=utcnow() - timedelta(days=400))
    with SessionLocal() as db:
        db.get(User, user["id"]).created_at = utcnow() - timedelta(hours=25)
        db.commit()
    services.cleanup()
    assert client.get("/api/me", headers=headers).status_code == 401
    member.get("/me")

    from dataclasses import replace

    from app.api import account as account_api
    monkeypatch.setattr(account_api, "settings", replace(settings, demo=False))
    assert client.post("/api/auth/guest").status_code == 404


def test_public_calculator(client):
    body = {"title": "Yoga mat", "sell": 30, "supplier": 5, "ship": 2, "ad_pct": 0.2}
    result = client.post("/api/calculate", json=body).json()
    assert result["duty"]["rate"] == pytest.approx(0.62)
    assert result["verdict"]["action"] == "SOURCE"
    assert client.post("/api/calculate", json={**body, "sell": 8}).json()["verdict"]["action"] == "SKIP"
    assert client.post("/api/calculate", json={**body, "sell": 0}).status_code == 422
