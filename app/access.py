"""
Access layer for third-party developers (runs before every request).

Who can call what:
  public data  (catalog, insights, watch blueprints)  anonymous  -> per-IP rate limit
                                                       X-API-Key  -> per-key rate limit + daily quota, usage tracked
  personal data (/me, /groups, /reports)               JWT only   -> an API key is refused (403 api_key_not_allowed)
  admin         (/admin)                               JWT with role=admin
  developer keys (/developer/keys)                     JWT only   (a user creates keys for their own apps)

The per-minute limiter is in memory (per server process): simple and enough for this project;
a shared store such as Redis would be needed with many servers. Daily quotas are stored in the
database, so they hold across processes and restarts.
"""
import threading
import time
from collections import defaultdict, deque

from flask import current_app, g, request

from .extensions import db
from .models import ApiKey, now
from .routes.utils import error

PUBLIC_BLUEPRINTS = {"catalog", "insights", "watch"}
PERSONAL_BLUEPRINTS = {"wallet", "groups", "reports", "admin", "developer"}

_hits = defaultdict(deque)
_lock = threading.Lock()


def _allow(identity, limit, window=60):
    """Sliding-window limiter. Returns (allowed, remaining, retry_after_seconds)."""
    t = time.time()
    with _lock:
        q = _hits[identity]
        while q and q[0] <= t - window:
            q.popleft()
        if len(q) >= limit:
            return False, 0, int(q[0] + window - t) + 1
        q.append(t)
        return True, limit - len(q), 0


def reset_limits():
    with _lock:
        _hits.clear()


def init_access(app):
    @app.before_request
    def check_access():
        bp = request.blueprint
        raw_key = request.headers.get("X-API-Key")
        g.api_key, g.rate_headers = None, {}

        if raw_key and bp in PERSONAL_BLUEPRINTS:
            return error("API keys give access to public pricing data only; personal and admin "
                         "endpoints require a user login (JWT).", 403, "api_key_not_allowed")
        if bp not in PUBLIC_BLUEPRINTS or request.method == "OPTIONS":
            return None

        cfg = current_app.config
        if raw_key:
            key = ApiKey.query.filter_by(key_hash=ApiKey.hash(raw_key)).first()
            if key is None or key.revoked_at is not None:
                return error("invalid or revoked API key", 401, "invalid_api_key")
            today = now().date().isoformat()
            if key.usage_date != today:
                key.usage_date, key.usage_today = today, 0
            if key.usage_today >= key.daily_quota:
                db.session.commit()
                return error("daily quota exceeded for this API key", 429, "quota_exceeded",
                             daily_quota=key.daily_quota)
            ok, remaining, retry = _allow(f"key:{key.id}", cfg["RATE_LIMIT_KEY_PER_MIN"])
            if not ok:
                resp = error("too many requests, slow down", 429, "rate_limited", retry_after=retry)
                resp[0].headers["Retry-After"] = str(retry)
                return resp
            key.usage_today += 1
            key.total_requests += 1
            key.last_used_at = now()
            db.session.commit()
            g.api_key = key
            g.rate_headers = {"X-RateLimit-Limit": str(cfg["RATE_LIMIT_KEY_PER_MIN"]),
                              "X-RateLimit-Remaining": str(remaining),
                              "X-Quota-Remaining": str(key.daily_quota - key.usage_today)}
            return None

        ident = request.headers.get("X-Forwarded-For", request.remote_addr or "?").split(",")[0].strip()
        ok, remaining, retry = _allow(f"ip:{ident}", cfg["RATE_LIMIT_ANON_PER_MIN"])
        if not ok:
            resp = error("too many anonymous requests; use an API key for higher limits", 429,
                         "rate_limited", retry_after=retry)
            resp[0].headers["Retry-After"] = str(retry)
            return resp
        g.rate_headers = {"X-RateLimit-Limit": str(cfg["RATE_LIMIT_ANON_PER_MIN"]),
                          "X-RateLimit-Remaining": str(remaining)}
        return None

    @app.after_request
    def add_rate_headers(resp):
        for k, v in getattr(g, "rate_headers", {}).items():
            resp.headers[k] = v
        return resp
