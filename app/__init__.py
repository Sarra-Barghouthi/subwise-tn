"""
SubWise TN — application factory.
Creates the Flask app, connects the database, JWT and Swagger, registers every module (blueprint).
"""
import json
import os
from datetime import timedelta

from flasgger import Swagger
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from .extensions import db, jwt

SWAGGER_TEMPLATE = {
    "info": {
        "title": "SubWise TN API",
        "version": "2.0",
        "description": (
            "Compare digital subscriptions for users in Tunisia, see their **true cost in TND** "
            "(FX fees, CTI allowance), find where to watch a title, track your own subscriptions, "
            "split shared plans with friends and report price changes.\n\n"
            "**Auth:** call `POST /api/v2/auth/login`, copy the `access_token`, click **Authorize** "
            "and enter `Bearer <token>`."
        ),
    },
    "securityDefinitions": {
        "Bearer": {"type": "apiKey", "name": "Authorization", "in": "header",
                   "description": "Bearer <JWT token>"}
    },
    "tags": [
        {"name": "Auth", "description": "Register, login (JWT)"},
        {"name": "Catalog", "description": "Services, plans, telco bundles (public)"},
        {"name": "Insights", "description": "Compare, recommend, true cost, stats, rates"},
        {"name": "Watch", "description": "Where to watch a title in Tunisia (TMDB)"},
        {"name": "Wallet", "description": "My subscriptions, spending and CTI usage (login)"},
        {"name": "Groups", "description": "Split a shared plan with friends (login)"},
        {"name": "Reports", "description": "Community price reports (login)"},
        {"name": "Admin", "description": "Moderation and plan management (admin role)"},
    ],
}


def create_app(test_config=None):
    app = Flask(__name__, static_folder="static")
    db_url = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "subwise.db"))
    # PostgreSQL in production: use the psycopg2 driver (installed from requirements.txt)
    for prefix in ("postgres://", "postgresql://"):
        if db_url.startswith(prefix):
            db_url = "postgresql+psycopg2://" + db_url[len(prefix):]
    app.config.update(
        SQLALCHEMY_DATABASE_URI=db_url,
        # Neon suspends the database after 5 min idle: test each pooled connection before use
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 280},
        JWT_SECRET_KEY=os.environ.get("JWT_SECRET_KEY", "dev-secret-change-me-in-production-please"),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(hours=12),
        SWAGGER={"title": "SubWise TN API", "uiversion": 3, "specs_route": "/apidocs/"},
    )
    if test_config:
        app.config.update(test_config)
    app.json.sort_keys = False
    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    CORS(app)                                       # lets a website on another domain call the API
    Swagger(app, template=SWAGGER_TEMPLATE)

    from .routes import admin, auth, catalog, groups, insights, reports, wallet, watch
    for bp in (auth.bp, catalog.bp, insights.bp, watch.bp, wallet.bp, groups.bp, reports.bp, admin.bp):
        app.register_blueprint(bp, url_prefix="/api/v2")

    @app.get("/")
    def website():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/api/v2")
    def api_root():
        return jsonify({"name": "SubWise TN API", "version": "2.0", "docs": "/apidocs/",
                        "health": "/api/v2/health"})

    @app.get("/api/v2/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": getattr(e, "description", "bad request")}), 400

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"error": "login required", "detail": reason}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"error": "invalid token", "detail": reason}), 401

    @jwt.expired_token_loader
    def expired_token(_h, _p):
        return jsonify({"error": "token expired, login again"}), 401

    with app.app_context():
        try:
            db.create_all()
            seed_database()
        except (IntegrityError, OperationalError, ProgrammingError) as e:
            # another server worker created/seeded the database at the same moment: nothing to do
            db.session.rollback()
            if not isinstance(e, IntegrityError) and "already exists" not in str(e):
                raise
    return app


def seed_database():
    """Load data/seed_data.json and create the demo accounts, only if the DB is empty."""
    from .models import Bundle, Plan, PriceHistory, Service, User

    if Service.query.first():
        return
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "seed_data.json")
    with open(path, encoding="utf-8") as f:
        seed = json.load(f)
    for s in seed["services"]:
        db.session.add(Service(**s))
    for p in seed["plans"]:
        plan = Plan(**p)
        db.session.add(plan)
        db.session.flush()
        db.session.add(PriceHistory(plan_id=plan.id, old_price=None, new_price=plan.price,
                                    currency=plan.currency, source="seed"))
    for b in seed["bundles"]:
        db.session.add(Bundle(**dict(b, includes=",".join(b["includes"]))))

    admin = User(name="Admin", email="admin@subwise.tn", role="admin")
    admin.set_password(os.environ.get("ADMIN_PASSWORD", "Admin123!"))
    demo = User(name="Demo Student", email="demo@subwise.tn")
    demo.set_password("Demo123!")
    db.session.add_all([admin, demo])
    db.session.commit()
