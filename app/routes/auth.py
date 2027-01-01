"""Authentication: register, login (returns a JWT), current user."""
import re

from flask import Blueprint, jsonify
from flask_jwt_extended import create_access_token, jwt_required

from ..extensions import db
from ..models import User
from .utils import body, current_user_id, error

bp = Blueprint("auth", __name__)


@bp.post("/auth/register")
def register():
    """Create an account
    ---
    tags: [Auth]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name, email, password]
          properties:
            name: {type: string, example: Sarra}
            email: {type: string, example: sarra@example.com}
            password: {type: string, example: MyPass123!}
    responses:
      201: {description: Account created, returns user + token}
      400: {description: Missing or invalid fields}
      409: {description: Email already used}
    """
    data = body()
    name, email, password = data.get("name"), (data.get("email") or "").lower().strip(), data.get("password")
    if not (name and email and password):
        return error("name, email and password are required", 400)
    if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
        return error("invalid email", 400)
    if len(password) < 8:
        return error("password must be at least 8 characters", 400)
    if User.query.filter_by(email=email).first():
        return error("email already registered", 409)
    user = User(name=name, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify({"user": user.to_dict(), "access_token": token}), 201


@bp.post("/auth/login")
def login():
    """Login and get a JWT access token
    ---
    tags: [Auth]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            email: {type: string, example: demo@subwise.tn}
            password: {type: string, example: Demo123!}
    responses:
      200: {description: Returns access_token (valid 12h)}
      401: {description: Wrong email or password}
    """
    data = body()
    user = User.query.filter_by(email=(data.get("email") or "").lower().strip()).first()
    if not user or not user.check_password(data.get("password") or ""):
        return error("wrong email or password", 401)
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify({"access_token": token, "user": user.to_dict()})


@bp.get("/auth/me")
@jwt_required()
def me():
    """Who am I (from the token)
    ---
    tags: [Auth]
    security: [{Bearer: []}]
    responses:
      200: {description: Current user}
      401: {description: Missing or invalid token}
    """
    return jsonify(db.session.get(User, current_user_id()).to_dict())
