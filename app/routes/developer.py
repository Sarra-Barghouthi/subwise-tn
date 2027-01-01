"""Developer access: a logged-in user creates, lists and revokes API keys for their own apps."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import ApiKey, now
from .utils import body, current_user_id, error

bp = Blueprint("developer", __name__)
MAX_ACTIVE_KEYS = 5


@bp.post("/developer/keys")
@jwt_required()
def create_key():
    """Create an API key for a third-party app (the key is shown ONCE)
    ---
    tags: [Developer]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name]
          properties:
            name: {type: string, example: My budget app}
    responses:
      201:
        description: Key created. Store `api_key` now; only its hash is kept on the server.
        schema: {$ref: '#/definitions/ApiKeyCreated'}
      400: {description: Missing name, schema: {$ref: '#/definitions/Error'}}
      409: {description: Too many active keys, schema: {$ref: '#/definitions/Error'}}
    """
    name = (body().get("name") or "").strip()
    if not name or len(name) > 80:
        return error("give your app a name (1-80 characters)", 400, "invalid_name")
    active = ApiKey.query.filter_by(user_id=current_user_id(), revoked_at=None).count()
    if active >= MAX_ACTIVE_KEYS:
        return error(f"at most {MAX_ACTIVE_KEYS} active keys per account", 409, "too_many_keys")
    key, raw = ApiKey.generate(current_user_id(), name)
    db.session.add(key)
    db.session.commit()
    return jsonify(dict(key.to_dict(), api_key=raw,
                        usage="Send it in the X-API-Key header on public endpoints (/services, /plans, /compare...)")), 201


@bp.get("/developer/keys")
@jwt_required()
def list_keys():
    """List my API keys with their usage (the keys themselves are never shown again)
    ---
    tags: [Developer]
    security: [{Bearer: []}]
    responses:
      200: {description: My keys}
    """
    keys = ApiKey.query.filter_by(user_id=current_user_id()).order_by(ApiKey.created_at.desc())
    return jsonify([k.to_dict() for k in keys])


@bp.delete("/developer/keys/<int:key_id>")
@jwt_required()
def revoke_key(key_id):
    """Revoke one of my API keys (it stops working immediately)
    ---
    tags: [Developer]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: key_id, type: integer, required: true}
    responses:
      204: {description: Revoked}
      404: {description: Not found or not yours, schema: {$ref: '#/definitions/Error'}}
    """
    key = db.session.get(ApiKey, key_id)
    if not key or key.user_id != current_user_id():
        return error("API key not found", 404, "api_key_not_found")
    if key.revoked_at is None:
        key.revoked_at = now()
        db.session.commit()
    return "", 204
