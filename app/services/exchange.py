"""External API #1: live exchange rates (open.er-api.com, free, no key). Cached for 6 hours."""
import time

import requests

API_URL = "https://open.er-api.com/v6/latest/TND"
FALLBACK = {"TND": 1.0, "USD": 3.05, "EUR": 3.35}   # TND per 1 unit, used if the API is down
CACHE_SECONDS = 6 * 3600
_cache = {"rates": None, "fetched": 0, "source": None, "updated": None}


def get_rates():
    if _cache["rates"] and time.time() - _cache["fetched"] < CACHE_SECONDS:
        return _cache
    try:
        data = requests.get(API_URL, timeout=5).json()
        rates = {cur: 1 / v for cur, v in data["rates"].items() if v}   # 1 USD = x TND
        rates["TND"] = 1.0
        _cache.update(rates=rates, fetched=time.time(), source="open.er-api.com",
                      updated=data.get("time_last_update_utc"))
    except Exception:
        _cache.update(rates=FALLBACK, fetched=time.time(), source="fallback (static)", updated=None)
    return _cache


def to_tnd(amount, currency):
    if amount is None:
        return None
    rate = get_rates()["rates"].get(currency)
    return round(amount * rate, 2) if rate else None
