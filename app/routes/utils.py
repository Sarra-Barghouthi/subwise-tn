"""Small helpers shared by the route modules."""
from functools import wraps

from flask import jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request


def error(message, code):
    return jsonify({"error": message}), code


def current_user_id():
    return int(get_jwt_identity())


def admin_required(fn):
    """Allow the request only if the JWT belongs to an admin (role stored inside the token)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        if get_jwt().get("role") != "admin":
            return error("admin role required", 403)
        return fn(*args, **kwargs)
    return wrapper


def body():
    return request.get_json(silent=True) or {}
