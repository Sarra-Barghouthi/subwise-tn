"""
Business logic: the "true cost" of a subscription for someone living in Tunisia.

Why it matters: the sticker price is not what a Tunisian user pays.
  - card route   : foreign-currency price, converted to TND + bank/FX fees, and it
                   eats into the annual CTI allowance (carte technologique internationale, 1000 TND/year)
  - reseller     : local seller, paid in TND, more expensive but no card needed
  - telco bundle : included in a mobile plan, paid in TND
"""
import os

from .exchange import to_tnd

FX_FEE_RATE = float(os.environ.get("FX_FEE_RATE", "0.03"))   # estimated bank commission on foreign payments


def plan_cost(plan):
    """Return every cost figure for one plan, in TND."""
    if plan.price is None:
        return {"price_tnd": None, "monthly_tnd": None, "true_monthly_tnd": None,
                "per_seat_monthly_tnd": None, "uses_cti": False, "fx_fee_tnd": 0}
    price_tnd = to_tnd(plan.price, plan.currency)
    foreign = plan.currency != "TND"
    uses_cti = foreign and plan.channel == "official"           # paid abroad by card
    fx_fee = round(price_tnd * FX_FEE_RATE, 2) if uses_cti else 0
    monthly = round(price_tnd / plan.period_months, 2)
    true_monthly = round((price_tnd + fx_fee) / plan.period_months, 2)
    return {
        "price_tnd": price_tnd,
        "monthly_tnd": monthly,
        "true_monthly_tnd": true_monthly,
        "per_seat_monthly_tnd": round(true_monthly / (plan.seats or 1), 2),
        "uses_cti": uses_cti,
        "fx_fee_tnd": fx_fee,
    }


def plan_to_dict(plan, with_cost=True):
    d = {
        "id": plan.id, "service_id": plan.service_id, "service": plan.service.name,
        "category": plan.service.category, "name": plan.name, "audience": plan.audience,
        "seats": plan.seats, "price": plan.price, "currency": plan.currency,
        "period_months": plan.period_months, "channel": plan.channel,
        "source_url": plan.source_url, "verified_on": plan.verified_on, "status": plan.status,
    }
    if with_cost:
        d.update(plan_cost(plan))
    return d


def cti_usage(subscriptions, allowance):
    """How much of the yearly CTI allowance a user's card-paid subscriptions consume."""
    yearly = 0.0
    for sub in subscriptions:
        cost = plan_cost(sub.plan)
        if sub.payment_route == "card" and cost["uses_cti"] and cost["true_monthly_tnd"]:
            yearly += cost["true_monthly_tnd"] * 12
    yearly = round(yearly, 2)
    pct = round(100 * yearly / allowance, 1) if allowance else None
    months_left = round(allowance / (yearly / 12), 1) if yearly else None
    if pct is None or pct < 50:
        level = "ok"
    elif pct < 100:
        level = "warning"
    else:
        level = "exceeded"
    return {"allowance_tnd": allowance, "yearly_card_spend_tnd": yearly, "percent_used": pct,
            "months_until_exhausted": months_left, "level": level}
