"""
SubWise TN: a Tunisia-specific subscription pricing and payment-cost API.

SubWise does not replace catalogue or currency APIs: it REUSES them (TMDB for availability,
the Banque Centrale de Tunisie reference rates through Frankfurter, open.er-api as fallback)
and adds the layer they do not provide: Tunisian prices by payment channel (official, reseller,
telco), the estimated card fee, the CTI allowance rule and a verification trail for every price.

This module is the application factory: configuration, database, JWT, Swagger, access layer,
blueprints, seed data.
"""
import json
import logging
import os
from datetime import timedelta

from flasgger import Swagger
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from .extensions import db, jwt
from .swagger import SWAGGER_TEMPLATE

log = logging.getLogger("subwise")


def create_app(test_config=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__, static_folder="static")
    db_url = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "subwise.db"))
    # PostgreSQL in production: use the psycopg2 driver (installed from requirements.txt)
    for prefix in ("postgres://", "postgresql://"):
        if db_url.startswith(prefix):
            db_url = "postgresql+psycopg2://" + db_url[len(prefix):]
    secret = os.environ.get("JWT_SECRET_KEY", "dev-secret-change-me-in-production-please")
    if "DATABASE_URL" in os.environ and secret.startswith("dev-secret"):
        log.warning("JWT_SECRET_KEY is not set: using the development secret")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=db_url,
        # Neon suspends the database after 5 min idle: test each pooled connection before use
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 280},
        JWT_SECRET_KEY=secret,
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(hours=12),
        SWAGGER={"title": "SubWise TN API", "uiversion": 3, "specs_route": "/apidocs/"},
        RATE_LIMIT_ANON_PER_MIN=int(os.environ.get("RATE_LIMIT_ANON_PER_MIN", "60")),
        RATE_LIMIT_KEY_PER_MIN=int(os.environ.get("RATE_LIMIT_KEY_PER_MIN", "300")),
    )
    if test_config:
        app.config.update(test_config)
    app.json.sort_keys = False
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    # Public pricing data may be read from any website; tokens travel in headers, never cookies.
    origins = os.environ.get("CORS_ORIGINS", "*")
    CORS(app, resources={r"/api/*": {"origins": origins.split(",") if origins != "*" else "*"}})
    Swagger(app, template=SWAGGER_TEMPLATE)

    from .access import init_access
    from .routes import admin, auth, catalog, developer, groups, insights, reports, wallet, watch
    for bp in (auth.bp, catalog.bp, insights.bp, watch.bp, wallet.bp, groups.bp, reports.bp, admin.bp,
               developer.bp):
        app.register_blueprint(bp, url_prefix="/api/v2")
    init_access(app)

    from .routes.utils import error

    @app.get("/")
    def website():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/v2")
    def api_root():
        return jsonify({"name": "SubWise TN API", "version": "2.1", "docs": "/apidocs/",
                        "health": "/api/v2/health"})

    @app.get("/api/v2/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(404)
    def not_found(_e):
        return error("endpoint not found", 404, "endpoint_not_found")

    @app.errorhandler(405)
    def not_allowed(_e):
        return error("method not allowed on this endpoint", 405, "method_not_allowed")

    @app.errorhandler(400)
    def bad_request(e):
        return error(getattr(e, "description", "bad request"), 400)

    @app.errorhandler(500)
    def server_error(_e):
        return error("internal server error", 500)

    @jwt.unauthorized_loader
    def missing_token(reason):
        return error("login required", 401, "token_missing", detail=reason)

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return error("invalid token", 401, "token_invalid", detail=reason)

    @jwt.expired_token_loader
    def expired_token(_h, _p):
        return error("token expired, login again", 401, "token_expired")

    with app.app_context():
        try:
            db.create_all()
            _add_missing_columns()
            sync_seed()
        except (IntegrityError, OperationalError, ProgrammingError) as e:
            # another server worker created/seeded the database at the same moment: nothing to do
            db.session.rollback()
            if not isinstance(e, IntegrityError) and "already exists" not in str(e) \
                    and "duplicate column" not in str(e):
                raise
    return app


def _add_missing_columns():
    """Tiny migration: columns added after the first deployment (create_all does not alter tables)."""
    cols = {c["name"] for c in inspect(db.engine).get_columns("plans")}
    if "notes" not in cols:
        with db.engine.begin() as conn:
            conn.execute(text("ALTER TABLE plans ADD COLUMN notes VARCHAR(255)"))


def sync_seed():
    """Load data/seed_data.json into the database.

    - Missing services, plans and bundles are inserted; demo accounts are created once.
    - A plan still holding its seed values (its latest price change came from the seed) is updated
      from the file, so verified prices reach the live database.
    - A plan changed by an admin or an approved community report is NEVER overwritten.
    - A seed plan removed from the file is deleted only if no user references it.
    """
    from .models import (Bundle, Plan, PriceHistory, PriceReport, Service, SharingGroup, User,
                         UserSubscription)

    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "seed_data.json")
    with open(path, encoding="utf-8") as f:
        seed = json.load(f)

    for s in seed["services"]:
        svc = db.session.get(Service, s["id"])
        if svc is None:
            db.session.add(Service(**s))
        else:
            for k, v in s.items():
                setattr(svc, k, v)
    db.session.flush()

    wanted = {(p["service_id"], p["name"]) for p in seed["plans"]}
    existing = {(p.service_id, p.name): p for p in Plan.query.all()}
    fields = ("audience", "seats", "price", "currency", "period_months", "channel", "source_url",
              "verified_on", "status", "notes")
    for p in seed["plans"]:
        plan = existing.get((p["service_id"], p["name"]))
        if plan is None:
            plan = Plan(**p)
            db.session.add(plan)
            db.session.flush()
            db.session.add(PriceHistory(plan_id=plan.id, old_price=None, new_price=plan.price,
                                        currency=plan.currency, source="seed"))
            continue
        last = plan.history[-1].source if plan.history else "seed"
        if last != "seed":
            continue                                    # changed by an admin or the community: keep it
        if plan.price != p.get("price") or plan.currency != p.get("currency"):
            db.session.add(PriceHistory(plan_id=plan.id, old_price=plan.price, new_price=p.get("price"),
                                        currency=p.get("currency"), source="seed"))
        for k in fields:
            setattr(plan, k, p.get(k))

    for key, plan in existing.items():
        if key in wanted:
            continue
        last = plan.history[-1].source if plan.history else "seed"
        used = (UserSubscription.query.filter_by(plan_id=plan.id).first()
                or SharingGroup.query.filter_by(plan_id=plan.id).first()
                or PriceReport.query.filter_by(plan_id=plan.id).first())
        if last == "seed" and not used:
            db.session.delete(plan)

    have_bundles = {(b.operator, b.name): b for b in Bundle.query.all()}
    for b in seed["bundles"]:
        data = dict(b, includes=",".join(b["includes"]))
        row = have_bundles.get((b["operator"], b["name"]))
        if row is None:
            db.session.add(Bundle(**data))
        else:
            for k, v in data.items():
                setattr(row, k, v)

    if not User.query.filter_by(email="admin@subwise.tn").first():
        admin = User(name="Admin", email="admin@subwise.tn", role="admin")
        admin.set_password(os.environ.get("ADMIN_PASSWORD", "Admin123!"))
        db.session.add(admin)
    if not User.query.filter_by(email="demo@subwise.tn").first():
        demo = User(name="Demo Student", email="demo@subwise.tn")
        demo.set_password("Demo123!")
        db.session.add(demo)
    db.session.commit()
