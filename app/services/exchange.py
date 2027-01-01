"""
External exchange-rate sources, tried in order (results cached for 6 hours):

  1. Frankfurter, provider BCT  -> official reference rates of the Banque Centrale de Tunisie
                                   (https://frankfurter.dev/providers/bct/, free, no key)
  2. open.er-api.com            -> free aggregated rates (fallback)
  3. static table               -> last resort so the API keeps answering

IMPORTANT: these are REFERENCE rates. The rate a bank actually applies to a card payment
is different (bank margin + commission). SubWise models that difference separately as an
estimated fee (see pricing.py) and never presents a reference rate as a transaction rate.
"""
import logging
import os
import time
from decimal import Decimal

import requests

log = logging.getLogger("subwise.exchange")

FRANKFURTER_URL = "https://api.frankfurter.dev/v2/rate/{base}/TND?providers=BCT"
ER_API_URL = "https://open.er-api.com/v6/latest/TND"
CURRENCIES = ("USD", "EUR")
FALLBACK = {"TND": Decimal("1"), "USD": Decimal("3.15"), "EUR": Decimal("3.36")}   # TND per unit
FALLBACK_DATE = "2026-12-30"
CACHE_SECONDS = 6 * 3600
_cache = {"rates": None, "fetched": 0.0}


def _from_frankfurter():
    rates, dates = {"TND": Decimal("1")}, []
    for cur in CURRENCIES:
        data = requests.get(FRANKFURTER_URL.format(base=cur), timeout=5).json()
        rates[cur] = Decimal(str(data["rate"]))
        dates.append(data["date"])
    return {"rates": rates, "source": "Banque Centrale de Tunisie via Frankfurter",
            "source_url": "https://frankfurter.dev/providers/bct/", "rate_date": min(dates),
            "rate_type": "official reference rate"}


def _from_er_api():
    data = requests.get(ER_API_URL, timeout=5).json()
    rates = {"TND": Decimal("1")}
    for cur in CURRENCIES:
        rates[cur] = (Decimal("1") / Decimal(str(data["rates"][cur])))   # API gives 1 TND = x CUR
    return {"rates": rates, "source": "open.er-api.com", "source_url": "https://www.exchangerate-api.com",
            "rate_date": data.get("time_last_update_utc"), "rate_type": "aggregated market rate"}


def _static():
    return {"rates": dict(FALLBACK), "source": "static fallback", "source_url": None,
            "rate_date": FALLBACK_DATE, "rate_type": "static fallback (external sources unavailable)"}


def get_rates():
    """Return the cached rate set, refreshing it from the first source that answers."""
    if _cache["rates"] and time.time() - _cache["fetched"] < CACHE_SECONDS:
        return _cache["rates"]
    if os.environ.get("SUBWISE_RATES_OFFLINE") == "1":          # tests / offline development
        result = _static()
    else:
        result = None
        for provider in (_from_frankfurter, _from_er_api):
            try:
                result = provider()
                break
            except Exception as exc:                            # network error, bad JSON, missing key
                log.warning("exchange provider %s failed: %s", provider.__name__, exc)
        result = result or _static()
    _cache.update(rates=result, fetched=time.time())
    return result


def reset_cache():
    _cache.update(rates=None, fetched=0.0)


def rate(currency):
    return get_rates()["rates"].get(currency)


def to_tnd(amount, currency):
    """Convert an amount to TND with Decimal arithmetic; None if the price or rate is unknown."""
    if amount is None:
        return None
    r = rate(currency)
    return None if r is None else Decimal(str(amount)) * r
