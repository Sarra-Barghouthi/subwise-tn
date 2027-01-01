"""Automated tests: run with  pytest -q"""
import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    from app.access import reset_limits
    from app.services.exchange import reset_cache
    reset_limits()
    reset_cache()
    app = create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/test.db", "TESTING": True,
                      "RATE_LIMIT_ANON_PER_MIN": 10000, "RATE_LIMIT_KEY_PER_MIN": 10000})
    return app.test_client()


def login(client, email="demo@subwise.tn", password="Demo123!"):
    token = client.post("/api/v2/auth/login", json={"email": email, "password": password}).json["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_public_catalog(client):
    assert client.get("/api/v2/health").json["status"] == "ok"
    services = client.get("/api/v2/services?category=music").json
    assert {s["id"] for s in services} == {"spotify", "anghami"}
    plans = client.get("/api/v2/plans?audience=student&max_monthly=10").json
    assert plans[0]["name"] == "Premium Student" and plans[0]["true_monthly_tnd"] == 6.5


def test_true_cost_adds_fx_fee_for_foreign_card_payment(client):
    netflix_basic = next(p for p in client.get("/api/v2/plans?service_id=netflix").json if p["name"] == "Basic")
    assert netflix_basic["uses_cti"] is True
    assert netflix_basic["true_monthly_tnd"] > netflix_basic["monthly_tnd"]
    routes = client.get("/api/v2/payment-routes/shahid").json["routes"]
    assert any("telco" in r["route"] for r in routes)


def test_compare_and_recommend(client):
    cmp = client.get("/api/v2/compare?services=netflix,spotify").json["comparison"]
    assert cmp[0]["service_id"] == "spotify"
    rec = client.get("/api/v2/recommend?budget=30&audience=student&categories=music,video").json
    assert rec["total_tnd"] <= 30 and rec["recommendation"]
    assert client.get("/api/v2/recommend").status_code == 400


def test_auth_required_and_register(client):
    assert client.get("/api/v2/me/subscriptions").status_code == 401
    r = client.post("/api/v2/auth/register", json={"name": "Sarra", "email": "s@x.tn", "password": "short"})
    assert r.status_code == 400
    r = client.post("/api/v2/auth/register", json={"name": "Sarra", "email": "s@x.tn", "password": "LongPass1!"})
    assert r.status_code == 201 and "access_token" in r.json
    assert client.post("/api/v2/auth/register", json={"name": "S", "email": "s@x.tn",
                                                      "password": "LongPass1!"}).status_code == 409


def test_wallet_crud_and_cti(client):
    h = login(client)
    netflix = next(p for p in client.get("/api/v2/plans?service_id=netflix").json if p["name"] == "Premium")
    r = client.post("/api/v2/me/subscriptions", json={"plan_id": netflix["id"], "payment_route": "card",
                                                      "renewal_day": 10}, headers=h)
    assert r.status_code == 201
    sid = r.json["id"]
    summary = client.get("/api/v2/me/summary", headers=h).json
    assert summary["subscriptions"] == 1 and summary["cti"]["yearly_card_spend_tnd"] > 0
    assert client.put(f"/api/v2/me/subscriptions/{sid}", json={"payment_route": "reseller"},
                      headers=h).json["uses_cti"] is False
    assert client.delete(f"/api/v2/me/subscriptions/{sid}", headers=h).status_code == 204


def test_group_split(client):
    owner = login(client)
    client.post("/api/v2/auth/register", json={"name": "Friend", "email": "f@x.tn", "password": "LongPass1!"})
    friend = login(client, "f@x.tn", "LongPass1!")
    family = next(p for p in client.get("/api/v2/plans?service_id=spotify").json if p["audience"] == "family")
    g = client.post("/api/v2/groups", json={"name": "TBS", "plan_id": family["id"]}, headers=owner).json
    joined = client.post("/api/v2/groups/join", json={"invite_code": g["invite_code"]}, headers=friend).json
    assert joined["each_pays_monthly_tnd"] == round(family["true_monthly_tnd"] / 2, 2)


def test_report_moderation_updates_price_and_history(client):
    user, admin = login(client), login(client, "admin@subwise.tn", "Admin123!")
    plan = client.get("/api/v2/plans?service_id=spotify&audience=individual").json[0]
    rep = client.post("/api/v2/reports", json={"plan_id": plan["id"], "reported_price": 13.9,
                                               "currency": "TND"}, headers=user).json
    assert client.get("/api/v2/admin/reports", headers=user).status_code == 403
    client.post(f"/api/v2/admin/reports/{rep['id']}/approve", headers=admin)
    assert client.get(f"/api/v2/plans/{plan['id']}").json["price"] == 13.9
    assert len(client.get(f"/api/v2/plans/{plan['id']}/history").json["history"]) == 2


def test_swagger_and_website(client):
    assert client.get("/apispec_1.json").status_code == 200
    assert client.get("/").status_code == 200
