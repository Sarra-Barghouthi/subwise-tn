"""Regression tests for version 2.1: pricing maths, exchange sources, developer keys, limits,
pagination, error contract, data isolation, seed synchronisation, TMDB failures."""
import json
from decimal import Decimal

import pytest
import requests

from app import create_app
from app.access import reset_limits
from app.services import exchange


def make_app(tmp_path, **cfg):
    reset_limits()
    exchange.reset_cache()
    conf = {"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/t.db", "TESTING": True,
            "RATE_LIMIT_ANON_PER_MIN": 10000, "RATE_LIMIT_KEY_PER_MIN": 10000}
    conf.update(cfg)
    return create_app(conf)


@pytest.fixture
def client(tmp_path):
    return make_app(tmp_path).test_client()


def login(c, email="demo@subwise.tn", password="Demo123!"):
    tok = c.post("/api/v2/auth/login", json={"email": email, "password": password}).json["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def plan(c, service, name):
    return next(p for p in c.get(f"/api/v2/plans?service_id={service}").json if p["name"] == name)


# ---------------------------------------------------------------- pricing maths (Decimal)
def test_true_cost_formula_is_exact(client):
    # offline static rate: 1 USD = 3.15 TND. Basic 3.99 USD -> 12.5685 TND, +3% fee -> 12.945555 -> 12.95
    p = plan(client, "netflix", "Basic")
    assert p["price_tnd"] == 12.57 and p["fx_fee_tnd"] == 0.38 and p["true_monthly_tnd"] == 12.95
    assert p["uses_cti"] is True and p["fee_is_estimate"] is True and p["fx_fee_rate"] == 0.03
    # TND price, official channel: no fee, no CTI
    s = plan(client, "spotify", "Premium Individual")
    assert s["true_monthly_tnd"] == 12.5 and s["uses_cti"] is False and s["fx_fee_tnd"] == 0
    # 12-month reseller plan is spread over 12 months, per-seat divides by seats
    r = plan(client, "netflix", "Standard 12 months (reseller)")
    assert r["true_monthly_tnd"] == 35.0 and r["per_seat_monthly_tnd"] == 17.5 and r["uses_cti"] is False


def test_missing_price_is_never_invented(client):
    p = plan(client, "osn", "OSN+ monthly")
    assert p["price"] is None and p["true_monthly_tnd"] is None and p["status"] == "to_fill"
    stats = client.get("/api/v2/stats").json["data_quality"]
    assert stats == {"verified": 7, "to_verify": 11, "to_fill": 3}


def test_payment_routes_netflix_card_vs_reseller(client):
    r = client.get("/api/v2/payment-routes/netflix").json
    kinds = {x["channel"] for x in r["routes"]}
    assert {"official", "reseller"} <= kinds
    assert r["routes"] == sorted(r["routes"], key=lambda x: x["true_monthly_tnd"])
    assert all("source_url" in x and "status" in x for x in r["routes"])
    assert "rate_source" in r and "fee_note" in r


def test_student_budget_40(client):
    r = client.get("/api/v2/recommend?budget=40&audience=student&categories=music,video").json
    assert r["total_tnd"] <= 40 and r["recommendation"][0]["plan"] == "Premium Student"
    assert r["remaining_tnd"] == round(40 - r["total_tnd"], 2)


# ---------------------------------------------------------------- exchange sources
class FakeResp:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d


def test_rates_prefer_bct_then_fallback(monkeypatch):
    monkeypatch.delenv("SUBWISE_RATES_OFFLINE", raising=False)

    def bct_ok(url, timeout):
        if "frankfurter" in url:
            return FakeResp({"date": "2026-12-30", "rate": 3.1512 if "USD" in url else 3.36})
        raise AssertionError("fallback should not be called")
    monkeypatch.setattr(requests, "get", bct_ok)
    exchange.reset_cache()
    r = exchange.get_rates()
    assert r["source"].startswith("Banque Centrale de Tunisie") and r["rates"]["USD"] == Decimal("3.1512")

    def bct_down(url, timeout):
        if "frankfurter" in url:
            raise requests.ConnectionError("down")
        return FakeResp({"rates": {"USD": 0.32, "EUR": 0.3}, "time_last_update_utc": "today"})
    monkeypatch.setattr(requests, "get", bct_down)
    exchange.reset_cache()
    assert exchange.get_rates()["source"] == "open.er-api.com"

    def all_down(url, timeout):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(requests, "get", all_down)
    exchange.reset_cache()
    assert exchange.get_rates()["source"] == "static fallback"
    exchange.reset_cache()


def test_rates_endpoint_has_disclaimer(client):
    r = client.get("/api/v2/rates").json
    assert {"source", "rate_date", "rate_type", "tnd_per_unit", "disclaimer"} <= set(r)
    assert "not the rate a bank applies" in r["disclaimer"]


# ---------------------------------------------------------------- developer API keys
def test_api_key_lifecycle_and_usage(client):
    h = login(client)
    created = client.post("/api/v2/developer/keys", json={"name": "Budget app"}, headers=h)
    assert created.status_code == 201
    raw = created.json["api_key"]
    assert raw.startswith("sw_") and created.json["prefix"] == raw[:10]
    r = client.get("/api/v2/plans", headers={"X-API-Key": raw})
    assert r.status_code == 200 and "X-Quota-Remaining" in r.headers
    keys = client.get("/api/v2/developer/keys", headers=h).json
    assert keys[0]["total_requests"] == 1 and "api_key" not in keys[0]
    assert client.delete(f"/api/v2/developer/keys/{keys[0]['id']}", headers=h).status_code == 204
    r = client.get("/api/v2/plans", headers={"X-API-Key": raw})
    assert r.status_code == 401 and r.json["code"] == "invalid_api_key"


def test_api_key_is_stored_hashed(tmp_path):
    app = make_app(tmp_path)
    c = app.test_client()
    raw = c.post("/api/v2/developer/keys", json={"name": "x"}, headers=login(c)).json["api_key"]
    from app.models import ApiKey
    with app.app_context():
        k = ApiKey.query.first()
        assert k.key_hash != raw and len(k.key_hash) == 64 and k.key_hash == ApiKey.hash(raw)


def test_api_key_refused_on_personal_data(client):
    h = login(client)
    raw = client.post("/api/v2/developer/keys", json={"name": "x"}, headers=h).json["api_key"]
    r = client.get("/api/v2/me/summary", headers={"X-API-Key": raw})
    assert r.status_code == 403 and r.json["code"] == "api_key_not_allowed"
    assert client.get("/api/v2/admin/dashboard", headers={"X-API-Key": raw}).status_code == 403


def test_invalid_key_and_quota(tmp_path):
    app = make_app(tmp_path)
    c = app.test_client()
    assert c.get("/api/v2/services", headers={"X-API-Key": "sw_fake"}).json["code"] == "invalid_api_key"
    raw = c.post("/api/v2/developer/keys", json={"name": "q"}, headers=login(c)).json["api_key"]
    from app.extensions import db
    from app.models import ApiKey
    with app.app_context():
        k = ApiKey.query.first()
        k.daily_quota = 2
        db.session.commit()
    assert c.get("/api/v2/services", headers={"X-API-Key": raw}).status_code == 200
    assert c.get("/api/v2/services", headers={"X-API-Key": raw}).status_code == 200
    r = c.get("/api/v2/services", headers={"X-API-Key": raw})
    assert r.status_code == 429 and r.json["code"] == "quota_exceeded"


def test_anonymous_rate_limit(tmp_path):
    c = make_app(tmp_path, RATE_LIMIT_ANON_PER_MIN=3).test_client()
    codes = [c.get("/api/v2/services").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = c.get("/api/v2/services")
    assert r.json["code"] == "rate_limited" and "Retry-After" in r.headers
    assert c.get("/api/v2/health").status_code == 200          # health is never limited


def test_max_five_active_keys(client):
    h = login(client)
    for i in range(5):
        assert client.post("/api/v2/developer/keys", json={"name": f"k{i}"}, headers=h).status_code == 201
    assert client.post("/api/v2/developer/keys", json={"name": "k6"}, headers=h).json["code"] == "too_many_keys"


# ---------------------------------------------------------------- pagination + error contract + validation
def test_pagination_headers(client):
    full = client.get("/api/v2/plans")
    total = int(full.headers["X-Total-Count"])
    page = client.get("/api/v2/plans?page=2&per_page=5")
    assert len(page.json) == 5 and page.headers["X-Page"] == "2" and 'rel="next"' in page.headers["Link"]
    assert total == len(full.json) == 21


@pytest.mark.parametrize("url,code", [
    ("/api/v2/recommend", "invalid_parameter"),
    ("/api/v2/recommend?budget=-5", "invalid_parameter"),
    ("/api/v2/recommend?budget=30&categories=gaming", "invalid_parameter"),
    ("/api/v2/plans?audience=teacher", "invalid_parameter"),
    ("/api/v2/compare", "missing_parameter"),
    ("/api/v2/payment-routes/unknown", "unknown_service"),
    ("/api/v2/plans/99999", "unknown_plan"),
    ("/api/v2/watch", "invalid_parameter"),
    ("/api/v2/nothing-here", "endpoint_not_found"),
    ("/api/v2/me/summary", "token_missing"),
])
def test_error_contract(client, url, code):
    r = client.get(url)
    assert r.status_code >= 400 and r.json["code"] == code and r.json["status"] == r.status_code
    assert isinstance(r.json["error"], str)


def test_invalid_token(client):
    r = client.get("/api/v2/me/summary", headers={"Authorization": "Bearer not.a.token"})
    assert r.status_code == 401 and r.json["code"] == "token_invalid"


# ---------------------------------------------------------------- security and isolation
def test_user_data_isolation(client):
    a = login(client)
    client.post("/api/v2/auth/register", json={"name": "B", "email": "b@x.tn", "password": "LongPass1!"})
    b = login(client, "b@x.tn", "LongPass1!")
    sid = client.post("/api/v2/me/subscriptions", json={"plan_id": plan(client, "spotify", "Premium Family")["id"]},
                      headers=a).json["id"]
    assert client.get("/api/v2/me/subscriptions", headers=b).json == []
    assert client.put(f"/api/v2/me/subscriptions/{sid}", json={"renewal_day": 3}, headers=b).status_code == 404
    assert client.delete(f"/api/v2/me/subscriptions/{sid}", headers=b).status_code == 404
    assert len(client.get("/api/v2/me/subscriptions", headers=a).json) == 1


def test_admin_permissions(client):
    user, admin = login(client), login(client, "admin@subwise.tn", "Admin123!")
    assert client.get("/api/v2/admin/dashboard", headers=user).json["code"] == "admin_required"
    assert client.get("/api/v2/admin/dashboard", headers=admin).status_code == 200
    r = client.post("/api/v2/admin/plans", json={"service_id": "anghami", "name": "Test", "currency": "TND",
                                                  "price": 5}, headers=user)
    assert r.status_code == 403


# ---------------------------------------------------------------- seed synchronisation
def test_seed_sync_respects_admin_changes(tmp_path):
    app = make_app(tmp_path)
    c = app.test_client()
    admin = login(c, "admin@subwise.tn", "Admin123!")
    pid = plan(c, "spotify", "Premium Duo")["id"]
    c.put(f"/api/v2/admin/plans/{pid}", json={"price": 17.5}, headers=admin)
    # restarting the app re-runs the seed sync on the same database
    app2 = make_app(tmp_path)
    c2 = app2.test_client()
    assert plan(c2, "spotify", "Premium Duo")["price"] == 17.5            # admin change kept
    assert plan(c2, "spotify", "Premium Family")["price"] == 19.9         # seed value still there


def test_seed_sync_updates_seed_only_plans(tmp_path):
    app = make_app(tmp_path)
    from app.extensions import db
    from app.models import Plan
    with app.app_context():
        p = Plan.query.filter_by(service_id="chatgpt", name="Plus").first()
        p.price = 1.0                                   # simulate an outdated seed value in the database
        db.session.commit()
    c = make_app(tmp_path).test_client()
    assert plan(c, "chatgpt", "Plus")["price"] == 20.0


# ---------------------------------------------------------------- external API failure (TMDB)
def test_watch_without_key_and_with_failure(client, monkeypatch):
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    r = client.get("/api/v2/watch?title=Squid Game")
    assert r.status_code == 503 and r.json["code"] == "tmdb_not_configured"
    monkeypatch.setenv("TMDB_API_KEY", "x")

    def boom(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(requests, "get", boom)
    r = client.get("/api/v2/watch?title=Squid Game")
    assert r.status_code == 503 and r.json["code"] == "tmdb_unavailable"


def test_watch_combines_tmdb_with_prices(client, monkeypatch):
    monkeypatch.setenv("TMDB_API_KEY", "x")

    def fake(url, params=None, timeout=None):
        if "search" in url:
            return type("R", (), {"raise_for_status": lambda s: None,
                                  "json": lambda s: {"results": [{"media_type": "tv", "id": 93405, "name": "Squid Game",
                                                                  "first_air_date": "2021-09-17", "poster_path": "/p.jpg"}]}})()
        return type("R", (), {"raise_for_status": lambda s: None,
                              "json": lambda s: {"results": {"TN": {"flatrate": [{"provider_name": "Netflix"}]}}}})()
    monkeypatch.setattr(requests, "get", fake)
    r = client.get("/api/v2/watch?title=Squid Game").json
    assert r["streaming"] == ["Netflix"] and r["options"][0]["service_id"] == "netflix"
    assert r["options"][0]["true_monthly_tnd"] == plan(client, "netflix", "Basic")["true_monthly_tnd"]


def test_swagger_spec_has_schemas_and_api_key(client):
    spec = json.loads(client.get("/apispec_1.json").data)
    assert "ApiKey" in spec["securityDefinitions"] and "Plan" in spec["definitions"]
    assert "/api/v2/developer/keys" in spec["paths"]
    ref = spec["paths"]["/api/v2/compare"]["get"]["responses"]["200"]["schema"]["$ref"]
    assert ref.endswith("Comparison")
