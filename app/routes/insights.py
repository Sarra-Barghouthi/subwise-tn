"""Value-added analysis: compare, recommend, true cost per payment route, stats, exchange rates."""
from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Bundle, Plan, Service
from ..services.exchange import get_rates, to_tnd
from ..services.pricing import FX_FEE_RATE, plan_cost, plan_to_dict
from .utils import error

bp = Blueprint("insights", __name__)


def _priced(plans):
    return [p for p in plans if p["true_monthly_tnd"] is not None]


@bp.get("/compare")
def compare():
    """Compare services: cheapest plan of each, in TND (true cost)
    ---
    tags: [Insights]
    parameters:
      - {in: query, name: services, type: string, required: true, example: "netflix,shahid,youtube-premium"}
      - {in: query, name: audience, type: string, enum: [individual, student, duo, family]}
    responses:
      200: {description: Services ranked from cheapest to most expensive}
      400: {description: services parameter missing}
    """
    ids = [s.strip() for s in request.args.get("services", "").split(",") if s.strip()]
    if not ids:
        return error("give services, e.g. ?services=netflix,shahid", 400)
    audience = request.args.get("audience")
    rows = []
    for sid in ids:
        service = db.session.get(Service, sid)
        if not service:
            rows.append({"service_id": sid, "error": "unknown service"})
            continue
        plans = [plan_to_dict(p) for p in service.plans if not audience or p.audience == audience]
        priced = sorted(_priced(plans), key=lambda p: p["true_monthly_tnd"])
        best = priced[0] if priced else None
        rows.append({
            "service_id": sid, "service": service.name,
            "cheapest_plan": best["name"] if best else None,
            "channel": best["channel"] if best else None,
            "true_monthly_tnd": best["true_monthly_tnd"] if best else None,
            "uses_cti": best["uses_cti"] if best else None,
            "plans_with_price": len(priced), "plans_missing_price": len(plans) - len(priced),
        })
    rows.sort(key=lambda r: (r.get("true_monthly_tnd") is None, r.get("true_monthly_tnd") or 0))
    return jsonify({"currency": "TND", "fx_fee_rate": FX_FEE_RATE, "comparison": rows})


@bp.get("/payment-routes/<service_id>")
def payment_routes(service_id):
    """Every way to pay for a service from Tunisia (card, reseller, telco), cheapest first
    ---
    tags: [Insights]
    parameters:
      - {in: path, name: service_id, type: string, required: true, example: netflix}
    responses:
      200: {description: Payment options with true monthly cost and CTI impact}
      404: {description: Unknown service}
    """
    service = db.session.get(Service, service_id)
    if not service:
        return error("service not found", 404)
    routes = []
    for p in service.plans:
        c = plan_cost(p)
        if c["true_monthly_tnd"] is None:
            continue
        routes.append({"route": "card (official, abroad)" if c["uses_cti"] else p.channel,
                       "plan": p.name, "audience": p.audience, "true_monthly_tnd": c["true_monthly_tnd"],
                       "fx_fee_tnd": c["fx_fee_tnd"], "uses_cti": c["uses_cti"],
                       "needs_international_card": c["uses_cti"]})
    for b in Bundle.query.all():
        if service_id in (b.includes or "").split(",") and b.price is not None:
            routes.append({"route": f"telco bundle ({b.operator})", "plan": b.name, "audience": "individual",
                           "true_monthly_tnd": round(to_tnd(b.price, b.currency) / b.period_months, 2),
                           "fx_fee_tnd": 0, "uses_cti": False, "needs_international_card": False,
                           "note": f"includes {b.extras}"})
    routes.sort(key=lambda r: r["true_monthly_tnd"])
    return jsonify({"service": service.name, "routes": routes})


@bp.get("/recommend")
def recommend():
    """Best combination of subscriptions for a monthly budget
    ---
    tags: [Insights]
    parameters:
      - {in: query, name: budget, type: number, required: true, example: 40, description: monthly budget in TND}
      - {in: query, name: audience, type: string, enum: [individual, student, duo, family], default: individual}
      - {in: query, name: categories, type: string, example: "music,video", description: wanted categories}
      - {in: query, name: focus, type: string, enum: [arabic, international, mixed], description: content preference}
      - {in: query, name: avoid_cti, type: boolean, description: only plans payable without international card}
    responses:
      200: {description: Recommended plans, total and remaining budget}
      400: {description: budget missing}
    """
    budget = request.args.get("budget", type=float)
    if budget is None:
        return error("give a monthly budget in TND, e.g. ?budget=40", 400)
    audience = request.args.get("audience", "individual")
    wanted = [c for c in request.args.get("categories", "video,music,ai").split(",") if c]
    focus = request.args.get("focus")
    avoid_cti = request.args.get("avoid_cti", "false").lower() == "true"

    best = {}
    for p in Plan.query.join(Service).filter(Service.category.in_(wanted)):
        if p.audience not in (audience, "individual"):
            continue
        d = plan_to_dict(p)
        if d["true_monthly_tnd"] is None or (avoid_cti and d["uses_cti"]):
            continue
        cost = d["per_seat_monthly_tnd"] if audience in ("duo", "family") else d["true_monthly_tnd"]
        # content preference: plans matching the focus win ties, others get a small penalty
        score = cost * (1.0 if not focus or p.service.content_focus in (focus, "mixed") else 1.25)
        cat = p.service.category
        if cat not in best or score < best[cat][0]:
            best[cat] = (score, d, cost)

    chosen, total = [], 0.0
    for cat in wanted:
        if cat in best and total + best[cat][2] <= budget:
            _, d, cost = best[cat]
            chosen.append({"category": cat, "service": d["service"], "plan": d["name"], "plan_id": d["id"],
                           "monthly_tnd": cost, "uses_cti": d["uses_cti"]})
            total += cost
    skipped = [c for c in wanted if c not in [x["category"] for x in chosen]]
    return jsonify({"budget_tnd": budget, "audience": audience, "total_tnd": round(total, 2),
                    "remaining_tnd": round(budget - total, 2), "recommendation": chosen,
                    "not_included": skipped})


@bp.get("/stats")
def stats():
    """Market overview: min / average / max true monthly cost per category
    ---
    tags: [Insights]
    responses:
      200: {description: Stats per category + data quality}
    """
    per_cat, quality = {}, {"verified": 0, "to_verify": 0, "to_fill": 0}
    for p in Plan.query.all():
        quality[p.status] = quality.get(p.status, 0) + 1
        c = plan_cost(p)["true_monthly_tnd"]
        if c is not None:
            per_cat.setdefault(p.service.category, []).append(c)
    return jsonify({
        "categories": {k: {"plans": len(v), "min_tnd": min(v), "avg_tnd": round(sum(v) / len(v), 2),
                           "max_tnd": max(v)} for k, v in per_cat.items()},
        "data_quality": quality,
    })


@bp.get("/rates")
def rates():
    """Exchange rates used for conversion (external API open.er-api.com)
    ---
    tags: [Insights]
    responses:
      200: {description: TND value of 1 USD / 1 EUR}
    """
    r = get_rates()
    return jsonify({"source": r["source"], "updated": r["updated"],
                    "tnd_per_unit": {k: round(r["rates"][k], 3) for k in ("USD", "EUR") if k in r["rates"]}})
