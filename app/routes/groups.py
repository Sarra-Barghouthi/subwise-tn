"""Sharing groups (login required): friends share one duo/family plan and split the cost."""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import GroupMember, Plan, SharingGroup
from ..services.pricing import plan_cost
from .utils import body, current_user_id, error

bp = Blueprint("groups", __name__)


def group_to_dict(g):
    cost = plan_cost(g.plan)["true_monthly_tnd"]
    n = len(g.members)
    return {"id": g.id, "name": g.name, "invite_code": g.invite_code,
            "plan": f"{g.plan.service.name} - {g.plan.name}", "seats": g.plan.seats,
            "members": [m.user.name for m in g.members], "free_seats": max(g.plan.seats - n, 0),
            "plan_monthly_tnd": cost,
            "each_pays_monthly_tnd": round(cost / n, 2) if cost is not None and n else None,
            "if_full_each_pays_tnd": round(cost / g.plan.seats, 2) if cost is not None else None}


@bp.post("/groups")
@jwt_required()
def create_group():
    """Create a sharing group for a duo/family plan (you become the first member)
    ---
    tags: [Groups]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required: [name, plan_id]
          properties:
            name: {type: string, example: TBS friends Spotify}
            plan_id: {type: integer, example: 3}
    responses:
      201: {description: Group created with an invite code}
      400: {description: Plan must have more than one seat}
    """
    data = body()
    plan = db.session.get(Plan, data.get("plan_id") or 0)
    if not plan or not data.get("name"):
        return error("name and a valid plan_id are required", 400)
    if (plan.seats or 1) < 2:
        return error("this plan has only 1 seat, choose a duo/family plan", 400)
    g = SharingGroup(name=data["name"], owner_id=current_user_id(), plan_id=plan.id)
    db.session.add(g)
    db.session.flush()
    db.session.add(GroupMember(group_id=g.id, user_id=current_user_id()))
    db.session.commit()
    return jsonify(group_to_dict(g)), 201


@bp.post("/groups/join")
@jwt_required()
def join_group():
    """Join a group with its invite code
    ---
    tags: [Groups]
    security: [{Bearer: []}]
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            invite_code: {type: string, example: a1b2c3d4}
    responses:
      200: {description: Joined}
      404: {description: Wrong code}
      409: {description: Already a member or group full}
    """
    g = SharingGroup.query.filter_by(invite_code=body().get("invite_code")).first()
    if not g:
        return error("invalid invite code", 404)
    uid = current_user_id()
    if any(m.user_id == uid for m in g.members):
        return error("you are already in this group", 409)
    if len(g.members) >= g.plan.seats:
        return error("group is full", 409)
    db.session.add(GroupMember(group_id=g.id, user_id=uid))
    db.session.commit()
    return jsonify(group_to_dict(g))


@bp.get("/groups")
@jwt_required()
def my_groups():
    """List the groups I belong to, with how much each member pays
    ---
    tags: [Groups]
    security: [{Bearer: []}]
    responses:
      200: {description: My groups}
    """
    uid = current_user_id()
    groups = SharingGroup.query.join(GroupMember).filter(GroupMember.user_id == uid).all()
    return jsonify([group_to_dict(g) for g in groups])


@bp.delete("/groups/<int:group_id>/leave")
@jwt_required()
def leave_group(group_id):
    """Leave a group (the group is deleted when the owner leaves)
    ---
    tags: [Groups]
    security: [{Bearer: []}]
    parameters:
      - {in: path, name: group_id, type: integer, required: true}
    responses:
      204: {description: Left}
      404: {description: Not a member}
    """
    uid = current_user_id()
    g = db.session.get(SharingGroup, group_id)
    member = GroupMember.query.filter_by(group_id=group_id, user_id=uid).first() if g else None
    if not member:
        return error("you are not in this group", 404)
    if g.owner_id == uid:
        db.session.delete(g)
    else:
        db.session.delete(member)
    db.session.commit()
    return "", 204
