"""Community price reports (login required): keeps the data fresh without a paid data source."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import Plan, PriceReport
from .utils import paginate, body, current_user_id, error

bp = Blueprint("reports", __name__)


@bp.post("/reports")
@jwt_required()
def create_report():
    """Report a new price for a plan (goes to admin moderation)
    ---
    tags: [Reports]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [plan_id, reported_price, currency]
          properties:
            plan_id: {type: integer, example: 1}
            reported_price: {type: number, example: 13.5}
            currency: {type: string, example: TND}
            evidence_url: {type: string, example: "https://www.spotify.com/tn/premium/"}
            comment: {type: string, example: Price changed this month}
    responses:
      201: {description: Report created (status pending)}
      400: {description: Invalid data}
    """
    data = body()
    plan = db.session.get(Plan, data.get("plan_id") or 0)
    price = data.get("reported_price")
    currency = (data.get("currency") or "").upper()
    if not plan or not isinstance(price, (int, float)) or price <= 0 or currency not in ("TND", "USD", "EUR"):
        return error("valid plan_id, positive reported_price and currency TND|USD|EUR required", 400)
    r = PriceReport(user_id=current_user_id(), plan_id=plan.id, reported_price=float(price),
                    currency=currency, evidence_url=data.get("evidence_url"), comment=data.get("comment"))
    db.session.add(r)
    db.session.commit()
    return jsonify(r.to_dict()), 201


@bp.get("/reports/mine")
@jwt_required()
def my_reports():
    """My price reports and their status
    ---
    tags: [Reports]
    security: [{Bearer: []}]
    responses:
      200: {description: My reports}
    """
    rows = PriceReport.query.filter_by(user_id=current_user_id()).order_by(PriceReport.created_at.desc())
    return paginate([r.to_dict() for r in rows])
