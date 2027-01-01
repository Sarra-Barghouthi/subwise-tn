"""Admin back-office (admin role in JWT): moderate reports, manage plans, dashboard."""
from datetime import date

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity

from ..extensions import db
from ..models import Plan, PriceHistory, PriceReport, Service, User, UserSubscription
from ..services.pricing import plan_to_dict
from .utils import paginate, admin_required, body, error

bp = Blueprint("admin", __name__)
PLAN_FIELDS = ("name", "audience", "seats", "price", "currency", "period_months", "channel",
               "source_url", "verified_on", "status")


def _change_price(plan, new_price, currency, source):
    db.session.add(PriceHistory(plan_id=plan.id, old_price=plan.price, new_price=new_price,
                                currency=currency, source=source))
    plan.price, plan.currency = new_price, currency
    plan.verified_on, plan.status = date.today().isoformat(), "verified"


@bp.get("/admin/dashboard")
@admin_required
def dashboard():
    """Admin dashboard: platform numbers
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    responses:
      200: {description: Counts}
      403: {description: Not an admin}
    """
    return jsonify({
        "users": User.query.count(), "services": Service.query.count(), "plans": Plan.query.count(),
        "plans_missing_price": Plan.query.filter(Plan.price.is_(None)).count(),
        "tracked_subscriptions": UserSubscription.query.count(),
        "pending_reports": PriceReport.query.filter_by(status="pending").count(),
    })


@bp.get("/admin/reports")
@admin_required
def list_reports():
    """List community price reports
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: query, name: status, type: string, enum: [pending, approved, rejected], default: pending}
    responses:
      200: {description: Reports}
    """
    status = request.args.get("status", "pending")
    rows = PriceReport.query.filter_by(status=status).order_by(PriceReport.created_at)
    return paginate([r.to_dict() for r in rows])


@bp.post("/admin/reports/<int:report_id>/<action>")
@admin_required
def review_report(report_id, action):
    """Approve or reject a report (approve updates the plan price and its history)
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: report_id, type: integer, required: true}
      - {in: path, name: action, type: string, enum: [approve, reject], required: true}
    responses:
      200: {description: Report reviewed}
      404: {description: Not found}
      409: {description: Already reviewed}
    """
    r = db.session.get(PriceReport, report_id)
    if not r:
        return error("report not found", 404)
    if action not in ("approve", "reject"):
        return error("action must be approve or reject", 400)
    if r.status != "pending":
        return error("report already reviewed", 409)
    if action == "approve":
        _change_price(r.plan, r.reported_price, r.currency, "community_report")
    r.status = "approved" if action == "approve" else "rejected"
    r.reviewed_by = int(get_jwt_identity())
    db.session.commit()
    return jsonify(r.to_dict())


@bp.post("/admin/plans")
@admin_required
def create_plan():
    """Create a plan
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [service_id, name, currency]
          properties:
            service_id: {type: string, example: anghami}
            name: {type: string, example: Plus Student}
            audience: {type: string, example: student}
            seats: {type: integer, example: 1}
            price: {type: number, example: 5.9}
            currency: {type: string, example: TND}
            period_months: {type: integer, example: 1}
            channel: {type: string, example: official}
            source_url: {type: string}
    responses:
      201: {description: Created}
      400: {description: Invalid data}
    """
    data = body()
    if not db.session.get(Service, data.get("service_id") or ""):
        return error("unknown service_id", 400)
    if not data.get("name") or not data.get("currency"):
        return error("name and currency are required", 400)
    plan = Plan(service_id=data["service_id"], **{k: data[k] for k in PLAN_FIELDS if k in data})
    if plan.price is not None:
        plan.status, plan.verified_on = data.get("status", "verified"), date.today().isoformat()
    db.session.add(plan)
    db.session.flush()
    db.session.add(PriceHistory(plan_id=plan.id, old_price=None, new_price=plan.price,
                                currency=plan.currency, source="admin"))
    db.session.commit()
    return jsonify(plan_to_dict(plan)), 201


@bp.put("/admin/plans/<int:plan_id>")
@admin_required
def update_plan(plan_id):
    """Update a plan (a price change is saved in its history)
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: plan_id, type: integer, required: true}
      - in: body
        name: body
        schema:
          type: object
          properties:
            price: {type: number}
            currency: {type: string}
            status: {type: string}
            name: {type: string}
    responses:
      200: {description: Updated}
      404: {description: Not found}
    """
    plan = db.session.get(Plan, plan_id)
    if not plan:
        return error("plan not found", 404)
    data = body()
    if "price" in data and data["price"] != plan.price:
        _change_price(plan, data["price"], data.get("currency", plan.currency), "admin")
    for k in PLAN_FIELDS:
        if k in data and k != "price":
            setattr(plan, k, data[k])
    db.session.commit()
    return jsonify(plan_to_dict(plan))


@bp.delete("/admin/plans/<int:plan_id>")
@admin_required
def delete_plan(plan_id):
    """Delete a plan
    ---
    tags: [Admin]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: plan_id, type: integer, required: true}
    responses:
      204: {description: Deleted}
      404: {description: Not found}
      409: {description: Plan is used by users}
    """
    plan = db.session.get(Plan, plan_id)
    if not plan:
        return error("plan not found", 404)
    if UserSubscription.query.filter_by(plan_id=plan_id).first():
        return error("plan is in users' wallets, cannot delete", 409)
    db.session.delete(plan)
    db.session.commit()
    return "", 204
