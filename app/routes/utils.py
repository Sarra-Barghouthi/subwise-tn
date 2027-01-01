"""Helpers shared by the route modules: errors with machine-readable codes, auth guards, pagination."""
from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

DEFAULT_CODES = {400: "invalid_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
                 409: "conflict", 429: "rate_limited", 500: "server_error", 503: "upstream_unavailable"}


def error(message, status, code=None, **extra):
    """Every error has the same shape: {"error": human message, "code": machine code, "status": http}."""
    body = {"error": message, "code": code or DEFAULT_CODES.get(status, "error"), "status": status}
    body.update(extra)
    return jsonify(body), status


def current_user_id():
    return int(get_jwt_identity())


def admin_required(fn):
    """Allow the request only if the JWT belongs to an admin (role stored inside the token)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        if get_jwt().get("role") != "admin":
            return error("admin role required", 403, "admin_required")
        return fn(*args, **kwargs)
    return wrapper


def body():
    return request.get_json(silent=True) or {}


def paginate(items):
    """Optional pagination: ?page=&per_page= (max 100). Always returns a JSON list plus headers
    X-Total-Count, X-Page, X-Per-Page and a Link header, so existing clients keep working."""
    total = len(items)
    page = request.args.get("page", type=int)
    per_page = request.args.get("per_page", type=int)
    if page is None and per_page is None:
        resp = jsonify(items)
        resp.headers["X-Total-Count"] = str(total)
        return resp
    page, per_page = max(page or 1, 1), min(max(per_page or 20, 1), 100)
    chunk = items[(page - 1) * per_page: page * per_page]
    resp = jsonify(chunk)
    resp.headers.update({"X-Total-Count": str(total), "X-Page": str(page), "X-Per-Page": str(per_page)})
    last = max((total + per_page - 1) // per_page, 1)
    links = []
    base = request.base_url
    args = {k: v for k, v in request.args.items() if k not in ("page", "per_page")}
    query = "".join(f"&{k}={v}" for k, v in args.items())
    if page < last:
        links.append(f'<{base}?page={page + 1}&per_page={per_page}{query}>; rel="next"')
    if page > 1:
        links.append(f'<{base}?page={page - 1}&per_page={per_page}{query}>; rel="prev"')
    if links:
        resp.headers["Link"] = ", ".join(links)
    return resp
