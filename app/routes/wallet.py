"""Personal wallet (login required): CRUD on MY subscriptions + spending summary and CTI usage."""
from datetime import date

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import Plan, User, UserSubscription
from ..services.pricing import cti_usage, plan_cost, plan_to_dict
from .utils import body, current_user_id, error

bp = Blueprint("wallet", __name__)
ROUTES = ("card", "reseller", "telco")


def sub_to_dict(s):
    d = plan_to_dict(s.plan)
    return {"id": s.id, "plan_id": s.plan_id, "service": d["service"], "plan": d["name"],
            "category": d["category"], "payment_route": s.payment_route, "renewal_day": s.renewal_day,
            "true_monthly_tnd": d["true_monthly_tnd"], "uses_cti": d["uses_cti"] and s.payment_route == "card"}


def _mine(sub_id):
    s = db.session.get(UserSubscription, sub_id)
    return s if s and s.user_id == current_user_id() else None


@bp.get("/me/subscriptions")
@jwt_required()
def list_mine():
    """List my subscriptions
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    responses:
      200: {description: My subscriptions}
    """
    subs = UserSubscription.query.filter_by(user_id=current_user_id()).all()
    return jsonify([sub_to_dict(s) for s in subs])


@bp.post("/me/subscriptions")
@jwt_required()
def add_mine():
    """Add a subscription to my wallet
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [plan_id]
          properties:
            plan_id: {type: integer, example: 1}
            payment_route: {type: string, enum: [card, reseller, telco], example: card}
            renewal_day: {type: integer, example: 15}
    responses:
      201: {description: Added}
      400: {description: Invalid data}
    """
    data = body()
    plan = db.session.get(Plan, data.get("plan_id") or 0)
    if not plan:
        return error("unknown plan_id", 400, "unknown_plan")
    route = data.get("payment_route", "card")
    day = int(data.get("renewal_day", 1))
    if route not in ROUTES or not 1 <= day <= 28:
        return error("payment_route must be card|reseller|telco and renewal_day 1-28", 400)
    s = UserSubscription(user_id=current_user_id(), plan_id=plan.id, payment_route=route, renewal_day=day)
    db.session.add(s)
    db.session.commit()
    return jsonify(sub_to_dict(s)), 201


@bp.put("/me/subscriptions/<int:sub_id>")
@jwt_required()
def update_mine(sub_id):
    """Update one of my subscriptions
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: sub_id, type: integer, required: true}
      - in: body
        name: body
        schema:
          type: object
          properties:
            payment_route: {type: string, enum: [card, reseller, telco]}
            renewal_day: {type: integer}
            plan_id: {type: integer}
    responses:
      200: {description: Updated}
      404: {description: Not found or not yours}
    """
    s = _mine(sub_id)
    if not s:
        return error("subscription not found", 404, "unknown_subscription")
    data = body()
    if "payment_route" in data:
        if data["payment_route"] not in ROUTES:
            return error("payment_route must be card|reseller|telco", 400)
        s.payment_route = data["payment_route"]
    if "renewal_day" in data:
        s.renewal_day = int(data["renewal_day"])
    if "plan_id" in data and db.session.get(Plan, data["plan_id"]):
        s.plan_id = data["plan_id"]
    db.session.commit()
    return jsonify(sub_to_dict(s))


@bp.delete("/me/subscriptions/<int:sub_id>")
@jwt_required()
def delete_mine(sub_id):
    """Remove a subscription from my wallet
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: sub_id, type: integer, required: true}
    responses:
      204: {description: Deleted}
      404: {description: Not found or not yours}
    """
    s = _mine(sub_id)
    if not s:
        return error("subscription not found", 404, "unknown_subscription")
    db.session.delete(s)
    db.session.commit()
    return "", 204


@bp.get("/me/summary")
@jwt_required()
def summary():
    """My dashboard: monthly/yearly spend, CTI allowance usage, next renewals, savings tips
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    responses:
      200: {description: Spending summary, schema: {$ref: '#/definitions/Summary'}}
      401: {description: Missing or invalid token, schema: {$ref: '#/definitions/Error'}}
    """
    user = db.session.get(User, current_user_id())
    subs = UserSubscription.query.filter_by(user_id=user.id).all()
    monthly = round(sum(plan_cost(s.plan)["true_monthly_tnd"] or 0 for s in subs), 2)

    today = date.today().day
    renewals = sorted(({"service": s.plan.service.name, "plan": s.plan.name, "renewal_day": s.renewal_day,
                        "in_days": (s.renewal_day - today) % 30} for s in subs), key=lambda r: r["in_days"])

    # Savings tips: for each subscription, is there a cheaper plan of the same category?
    tips = []
    for s in subs:
        mine = plan_cost(s.plan)["true_monthly_tnd"]
        if mine is None:
            continue
        for p in Plan.query.all():
            if p.service.category != s.plan.service.category or p.id == s.plan_id:
                continue
            if p.audience not in ("individual", s.plan.audience):
                continue
            other = plan_cost(p)["true_monthly_tnd"]
            if other is not None and other < mine * 0.8:
                tips.append({"instead_of": f"{s.plan.service.name} {s.plan.name}",
                             "consider": f"{p.service.name} {p.name}", "save_monthly_tnd": round(mine - other, 2)})
    tips.sort(key=lambda t: -t["save_monthly_tnd"])
    return jsonify({"subscriptions": len(subs), "monthly_tnd": monthly, "yearly_tnd": round(monthly * 12, 2),
                    "cti": cti_usage(subs, user.cti_allowance), "upcoming_renewals": renewals[:5],
                    "savings_tips": tips[:5]})


@bp.put("/me/cti")
@jwt_required()
def set_cti():
    """Set my annual CTI allowance (default 1000 TND)
    ---
    tags: [Wallet]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        schema:
          type: object
          properties:
            cti_allowance: {type: number, example: 1000}
    responses:
      200: {description: Updated user}
    """
    user = db.session.get(User, current_user_id())
    value = body().get("cti_allowance")
    if not isinstance(value, (int, float)) or value < 0:
        return error("cti_allowance must be a positive number", 400)
    user.cti_allowance = float(value)
    db.session.commit()
    return jsonify(user.to_dict())
