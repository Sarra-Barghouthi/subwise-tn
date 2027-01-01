"""Public catalog: services, plans (with true cost), telco bundles, price history."""
from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Bundle, Plan, Service
from ..services.exchange import to_tnd
from ..services.pricing import plan_to_dict
from .utils import error, paginate

bp = Blueprint("catalog", __name__)


@bp.get("/services")
def list_services():
    """List subscription services
    ---
    tags: [Catalog]
    parameters:
      - {in: query, name: category, type: string, enum: [video, music, ai]}
      - {in: query, name: content_focus, type: string, enum: [arabic, international, mixed]}
    security: [{}, {ApiKey: []}]
    responses:
      200: {description: List of services, schema: {type: array, items: {$ref: '#/definitions/Service'}}}
    """
    q = Service.query
    for field in ("category", "content_focus"):
        if request.args.get(field):
            q = q.filter(getattr(Service, field) == request.args[field])
    return paginate([s.to_dict() for s in q.order_by(Service.name)])


@bp.get("/services/<service_id>")
def get_service(service_id):
    """One service with all its plans
    ---
    tags: [Catalog]
    parameters:
      - {in: path, name: service_id, type: string, required: true, example: spotify}
    responses:
      200: {description: Service + plans}
      404: {description: Not found, schema: {$ref: '#/definitions/Error'}}
    security: [{}, {ApiKey: []}]
    """
    s = db.session.get(Service, service_id)
    if not s:
        return error("service not found", 404, "unknown_service")
    return jsonify(dict(s.to_dict(), plans=[plan_to_dict(p) for p in s.plans]))


@bp.get("/plans")
def list_plans():
    """List plans with their true cost in TND
    ---
    tags: [Catalog]
    parameters:
      - {in: query, name: service_id, type: string}
      - {in: query, name: category, type: string, enum: [video, music, ai]}
      - {in: query, name: audience, type: string, enum: [individual, student, duo, family]}
      - {in: query, name: channel, type: string, enum: [official, reseller, telco]}
      - {in: query, name: status, type: string, enum: [verified, to_verify, to_fill]}
      - {in: query, name: max_monthly, type: number, description: max true monthly cost in TND}
      - {in: query, name: sort, type: string, enum: [price, name], default: price}
      - {in: query, name: page, type: integer, description: optional page number}
      - {in: query, name: per_page, type: integer, description: 'items per page (max 100)'}
    security: [{}, {ApiKey: []}]
    responses:
      200:
        description: Plans with their true cost, cheapest first. Header X-Total-Count gives the total.
        schema: {type: array, items: {$ref: '#/definitions/Plan'}}
      400: {description: Invalid filter, schema: {$ref: '#/definitions/Error'}}
    """
    allowed = {"audience": ("individual", "student", "duo", "family"), "channel": ("official", "reseller", "telco"),
               "status": ("verified", "to_verify", "to_fill"), "category": ("video", "music", "ai")}
    for field, values in allowed.items():
        v = request.args.get(field)
        if v and v not in values:
            return error(f"{field} must be one of {', '.join(values)}", 400, "invalid_parameter", parameter=field)
    q = Plan.query.join(Service)
    for field in ("service_id", "audience", "channel", "status"):
        if request.args.get(field):
            q = q.filter(getattr(Plan, field) == request.args[field])
    if request.args.get("category"):
        q = q.filter(Service.category == request.args["category"])
    plans = [plan_to_dict(p) for p in q]
    max_monthly = request.args.get("max_monthly", type=float)
    if max_monthly is not None:
        plans = [p for p in plans if p["true_monthly_tnd"] is not None and p["true_monthly_tnd"] <= max_monthly]
    if request.args.get("sort", "price") == "price":
        plans.sort(key=lambda p: (p["true_monthly_tnd"] is None, p["true_monthly_tnd"] or 0))
    else:
        plans.sort(key=lambda p: (p["service"], p["name"]))
    return paginate(plans)


@bp.get("/plans/<int:plan_id>")
def get_plan(plan_id):
    """One plan
    ---
    tags: [Catalog]
    parameters:
      - {in: path, name: plan_id, type: integer, required: true}
    responses:
      200: {description: Plan, schema: {$ref: '#/definitions/Plan'}}
      404: {description: Not found, schema: {$ref: '#/definitions/Error'}}
    security: [{}, {ApiKey: []}]
    """
    p = db.session.get(Plan, plan_id)
    return jsonify(plan_to_dict(p)) if p else error("plan not found", 404, "unknown_plan")


@bp.get("/plans/<int:plan_id>/history")
def plan_history(plan_id):
    """Price history of a plan (trend)
    ---
    tags: [Catalog]
    parameters:
      - {in: path, name: plan_id, type: integer, required: true}
    responses:
      200: {description: List of price changes, oldest first}
      404: {description: Not found}
    """
    p = db.session.get(Plan, plan_id)
    if not p:
        return error("plan not found", 404, "unknown_plan")
    return jsonify({"plan": f"{p.service.name} - {p.name}", "history": [h.to_dict() for h in p.history]})


@bp.get("/bundles")
def list_bundles():
    """Telco bundles that include a subscription
    ---
    tags: [Catalog]
    parameters:
      - {in: query, name: operator, type: string, example: Ooredoo}
      - {in: query, name: includes, type: string, example: shahid, description: service id}
    responses:
      200: {description: List of bundles}
    """
    q = Bundle.query
    if request.args.get("operator"):
        q = q.filter(Bundle.operator.ilike(request.args["operator"]))
    out = []
    for b in q:
        inc = [x for x in (b.includes or "").split(",") if x]
        if request.args.get("includes") and request.args["includes"] not in inc:
            continue
        out.append({"id": b.id, "operator": b.operator, "name": b.name, "price": b.price,
                    "currency": b.currency, "price_tnd": to_tnd(b.price, b.currency),
                    "period_months": b.period_months, "includes": inc, "extras": b.extras,
                    "source_url": b.source_url, "verified_on": b.verified_on, "status": b.status})
    return jsonify(out)
