"""
Pricing engine: the "true cost" of a subscription for someone living in Tunisia.
All money arithmetic uses Decimal and is rounded once, at the end, to 0.01 TND.

  price_tnd          = price x reference rate (BCT)                       (one billing payment)
  fx_fee_tnd         = price_tnd x FX_FEE_RATE   only for a foreign-currency price paid by card
                       on the official site (ESTIMATE of bank margin + commission, not an official fee)
  true_monthly_tnd   = (price_tnd + fx_fee_tnd) / period_months
  per_seat_monthly   = true_monthly_tnd / seats
  uses_cti           = the payment goes through the Carte Technologique Internationale
                       (foreign currency + official channel), so it counts against the yearly allowance

Payment channels:
  official : the provider's own site or app, paid by card
  reseller : a local seller, paid in TND (no CTI, usually more expensive)
  telco    : carrier billing or a mobile bundle, paid in TND
"""
import os
from decimal import ROUND_HALF_UP, Decimal

from .exchange import get_rates, to_tnd

FX_FEE_RATE = Decimal(os.environ.get("FX_FEE_RATE", "0.03"))
CENT = Decimal("0.01")
FEE_NOTE = "Estimated bank margin and commission on a foreign-currency card payment; real fees depend on the bank."


def money(value):
    """Decimal -> float rounded to 2 decimals for JSON (None stays None)."""
    return None if value is None else float(Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def _cost(plan):
    """Decimal figures for one plan (None when the price is unknown)."""
    if plan.price is None:
        return None
    price_tnd = to_tnd(plan.price, plan.currency)
    if price_tnd is None:
        return None
    uses_cti = plan.currency != "TND" and plan.channel == "official"
    fee = price_tnd * FX_FEE_RATE if uses_cti else Decimal("0")
    months = Decimal(plan.period_months or 1)
    true_monthly = (price_tnd + fee) / months
    return {"price_tnd": price_tnd, "fee": fee, "monthly": price_tnd / months,
            "true_monthly": true_monthly, "per_seat": true_monthly / Decimal(plan.seats or 1),
            "uses_cti": uses_cti}


def plan_cost(plan):
    """JSON-ready cost figures for one plan, in TND."""
    c = _cost(plan)
    if c is None:
        return {"price_tnd": None, "monthly_tnd": None, "true_monthly_tnd": None,
                "per_seat_monthly_tnd": None, "uses_cti": False, "fx_fee_tnd": 0.0,
                "fx_fee_rate": None, "fee_is_estimate": False}
    return {"price_tnd": money(c["price_tnd"]), "monthly_tnd": money(c["monthly"]),
            "true_monthly_tnd": money(c["true_monthly"]), "per_seat_monthly_tnd": money(c["per_seat"]),
            "uses_cti": c["uses_cti"], "fx_fee_tnd": money(c["fee"]),
            "fx_fee_rate": float(FX_FEE_RATE) if c["uses_cti"] else None,
            "fee_is_estimate": c["uses_cti"]}


def true_monthly(plan):
    """Decimal true monthly cost, or None (for sorting and sums)."""
    c = _cost(plan)
    return None if c is None else c["true_monthly"]


def plan_to_dict(plan, with_cost=True):
    d = {
        "id": plan.id, "service_id": plan.service_id, "service": plan.service.name,
        "category": plan.service.category, "name": plan.name, "audience": plan.audience,
        "seats": plan.seats, "price": plan.price, "currency": plan.currency,
        "period_months": plan.period_months, "channel": plan.channel,
        "source_url": plan.source_url, "verified_on": plan.verified_on, "status": plan.status,
        "notes": plan.notes,
    }
    if with_cost:
        d.update(plan_cost(plan))
    return d


def rate_info():
    r = get_rates()
    return {"rate_source": r["source"], "rate_date": r["rate_date"], "rate_type": r["rate_type"]}


def cti_usage(subscriptions, allowance):
    """Share of the yearly CTI allowance used by the subscriptions paid by card in a foreign currency."""
    yearly = Decimal("0")
    for sub in subscriptions:
        c = _cost(sub.plan)
        if sub.payment_route == "card" and c and c["uses_cti"]:
            yearly += c["true_monthly"] * 12
    allowance_d = Decimal(str(allowance or 0))
    pct = (yearly / allowance_d * 100) if allowance_d else None
    months_left = (allowance_d / (yearly / 12)) if yearly else None
    if pct is None or pct < 50:
        level = "ok"
    elif pct < 100:
        level = "warning"
    else:
        level = "exceeded"
    return {"allowance_tnd": float(allowance_d), "yearly_card_spend_tnd": money(yearly),
            "percent_used": None if pct is None else float(pct.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
            "months_until_exhausted": None if months_left is None else float(months_left.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
            "level": level}
