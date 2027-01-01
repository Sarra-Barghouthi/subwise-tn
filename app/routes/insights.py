"""Value-added analysis: compare, payment routes, recommend, stats, exchange rates (public)."""
from decimal import Decimal

from flask import Blueprint, jsonify, request

from ..extensions import db
from ..models import Bundle, Plan, Service
from ..services.exchange import get_rates, to_tnd
from ..services.pricing import FEE_NOTE, FX_FEE_RATE, money, plan_cost, plan_to_dict, rate_info, true_monthly
from .utils import error

bp = Blueprint("insights", __name__)
AUDIENCES = ("individual", "student", "duo", "family")
CATEGORIES = ("video", "music", "ai")


def _priced(plans):
    return [p for p in plans if p["true_monthly_tnd"] is not None]


@bp.get("/compare")
def compare():
    """Compare services: the cheapest plan of each, as a true monthly cost in TND
    ---
    tags: [Insights]
    security: [{}, {ApiKey: []}]
    parameters:
      - {in: query, name: services, type: string, required: true, example: "netflix,shahid,spotify", description: comma-separated service ids}
      - {in: query, name: audience, type: string, enum: [individual, student, duo, family]}
    responses:
      200: {description: Services ranked from cheapest to most expensive, schema: {$ref: '#/definitions/Comparison'}}
      400: {description: services parameter missing, schema: {$ref: '#/definitions/Error'}}
    """
    ids = [s.strip() for s in request.args.get("services", "").split(",") if s.strip()]
    if not ids:
        return error("give services, e.g. ?services=netflix,shahid", 400, "missing_parameter", parameter="services")
    if len(ids) > 20:
        return error("compare at most 20 services at once", 400, "too_many_values")
    audience = request.args.get("audience")
    if audience and audience not in AUDIENCES:
        return error(f"audience must be one of {', '.join(AUDIENCES)}", 400, "invalid_parameter", parameter="audience")
    rows = []
    for sid in ids:
        service = db.session.get(Service, sid)
        if not service:
            rows.append({"service_id": sid, "error": "unknown service", "code": "unknown_service"})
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
            "status": best["status"] if best else None,
            "plans_with_price": len(priced), "plans_missing_price": len(plans) - len(priced),
        })
    rows.sort(key=lambda r: (r.get("true_monthly_tnd") is None, r.get("true_monthly_tnd") or 0))
    return jsonify(dict({"currency": "TND", "fx_fee_rate": float(FX_FEE_RATE)}, **rate_info(), comparison=rows))


@bp.get("/payment-routes/<service_id>")
def payment_routes(service_id):
    """Every way to pay for a service from Tunisia (card, reseller, telco), cheapest first
    ---
    tags: [Insights]
    security: [{}, {ApiKey: []}]
    parameters:
      - {in: path, name: service_id, type: string, required: true, example: netflix}
    responses:
      200: {description: Payment routes with true monthly cost and CTI impact, schema: {$ref: '#/definitions/PaymentRoutes'}}
      404: {description: Unknown service, schema: {$ref: '#/definitions/Error'}}
    """
    service = db.session.get(Service, service_id)
    if not service:
        return error("service not found", 404, "unknown_service")
    routes = []
    for p in service.plans:
        c = plan_cost(p)
        if c["true_monthly_tnd"] is None:
            continue
        routes.append({"route": "card (official, abroad)" if c["uses_cti"] else p.channel,
                       "plan": p.name, "channel": p.channel, "audience": p.audience,
                       "true_monthly_tnd": c["true_monthly_tnd"], "fx_fee_tnd": c["fx_fee_tnd"],
                       "uses_cti": c["uses_cti"], "needs_international_card": c["uses_cti"],
                       "status": p.status, "source_url": p.source_url})
    for b in Bundle.query.all():
        if service_id in (b.includes or "").split(",") and b.price is not None:
            monthly = to_tnd(b.price, b.currency) / Decimal(b.period_months or 1)
            routes.append({"route": f"telco bundle ({b.operator})", "plan": b.name, "channel": "telco",
                           "audience": "individual", "true_monthly_tnd": money(monthly), "fx_fee_tnd": 0.0,
                           "uses_cti": False, "needs_international_card": False, "status": b.status,
                           "source_url": b.source_url, "note": f"includes {b.extras}"})
    routes.sort(key=lambda r: r["true_monthly_tnd"])
    return jsonify(dict({"service": service.name}, **rate_info(), fee_note=FEE_NOTE, routes=routes))


@bp.get("/recommend")
def recommend():
    """Best combination of subscriptions for a monthly budget in TND
    ---
    tags: [Insights]
    security: [{}, {ApiKey: []}]
    parameters:
      - {in: query, name: budget, type: number, required: true, example: 40, description: monthly budget in TND}
      - {in: query, name: audience, type: string, enum: [individual, student, duo, family], default: individual}
      - {in: query, name: categories, type: string, example: "music,video", description: wanted categories}
      - {in: query, name: focus, type: string, enum: [arabic, international, mixed], description: content preference}
      - {in: query, name: avoid_cti, type: boolean, description: only plans payable without an international card}
      - {in: query, name: verified_only, type: boolean, description: only prices checked on the seller's page}
    responses:
      200: {description: Recommended plans, total and remaining budget, schema: {$ref: '#/definitions/Recommendation'}}
      400: {description: budget missing or invalid, schema: {$ref: '#/definitions/Error'}}
    """
    budget = request.args.get("budget", type=float)
    if budget is None or budget < 0 or budget > 10000:
        return error("give a monthly budget in TND between 0 and 10000, e.g. ?budget=40", 400,
                     "invalid_parameter", parameter="budget")
    audience = request.args.get("audience", "individual")
    if audience not in AUDIENCES:
        return error(f"audience must be one of {', '.join(AUDIENCES)}", 400, "invalid_parameter", parameter="audience")
    wanted = [c for c in request.args.get("categories", "video,music,ai").split(",") if c]
    if any(c not in CATEGORIES for c in wanted):
        return error(f"categories must be among {', '.join(CATEGORIES)}", 400, "invalid_parameter", parameter="categories")
    focus = request.args.get("focus")
    avoid_cti = request.args.get("avoid_cti", "false").lower() == "true"
    verified_only = request.args.get("verified_only", "false").lower() == "true"

    best = {}
    for p in Plan.query.join(Service).filter(Service.category.in_(wanted)):
        if p.audience not in (audience, "individual"):
            continue
        if verified_only and p.status != "verified":
            continue
        d = plan_to_dict(p)
        if d["true_monthly_tnd"] is None or (avoid_cti and d["uses_cti"]):
            continue
        cost = d["per_seat_monthly_tnd"] if audience in ("duo", "family") else d["true_monthly_tnd"]
        # content preference: matching plans win; others get a 25% penalty in the ranking only
        score = cost * (1.0 if not focus or p.service.content_focus in (focus, "mixed") else 1.25)
        cat = p.service.category
        if cat not in best or score < best[cat][0]:
            best[cat] = (score, d, cost)

    chosen, total = [], Decimal("0")
    for cat in wanted:
        if cat in best and total + Decimal(str(best[cat][2])) <= Decimal(str(budget)):
            _, d, cost = best[cat]
            chosen.append({"category": cat, "service": d["service"], "plan": d["name"], "plan_id": d["id"],
                           "monthly_tnd": cost, "uses_cti": d["uses_cti"], "status": d["status"]})
            total += Decimal(str(cost))
    skipped = [c for c in wanted if c not in [x["category"] for x in chosen]]
    return jsonify({"budget_tnd": budget, "audience": audience, "total_tnd": money(total),
                    "remaining_tnd": money(Decimal(str(budget)) - total), "recommendation": chosen,
                    "not_included": skipped, "method": "cheapest eligible plan per category, in the order requested"})


@bp.get("/stats")
def stats():
    """Market overview: min / average / max true monthly cost per category, and data quality
    ---
    tags: [Insights]
    security: [{}, {ApiKey: []}]
    responses:
      200: {description: Stats per category + count of verified / to_verify / to_fill prices}
    """
    per_cat, quality = {}, {"verified": 0, "to_verify": 0, "to_fill": 0}
    for p in Plan.query.all():
        quality[p.status] = quality.get(p.status, 0) + 1
        c = true_monthly(p)
        if c is not None:
            per_cat.setdefault(p.service.category, []).append(c)
    return jsonify({
        "categories": {k: {"plans": len(v), "min_tnd": money(min(v)), "avg_tnd": money(sum(v) / len(v)),
                           "max_tnd": money(max(v))} for k, v in per_cat.items()},
        "data_quality": quality,
    })


@bp.get("/rates")
def rates():
    """Exchange rates used for conversion, with their source and date
    ---
    tags: [Insights]
    security: [{}, {ApiKey: []}]
    responses:
      200: {description: TND value of 1 USD and 1 EUR, schema: {$ref: '#/definitions/Rates'}}
    """
    r = get_rates()
    return jsonify({"source": r["source"], "source_url": r["source_url"], "rate_date": r["rate_date"],
                    "rate_type": r["rate_type"],
                    "tnd_per_unit": {k: float(r["rates"][k].quantize(Decimal("0.0001"))) for k in ("USD", "EUR")},
                    "disclaimer": "Reference rates, not the rate a bank applies to a card payment. "
                                  "SubWise adds a separate estimated card fee for foreign-currency payments."})
