"""
Database tables (SQLAlchemy models).

  User ─┬─< UserSubscription >── Plan >── Service
        ├─< PriceReport >─────── Plan
        └─< GroupMember >── SharingGroup >── Plan
  Plan ─< PriceHistory           Bundle (telco offers)
  User ─< ApiKey                   (developer access for third-party apps)
"""
import hashlib
import secrets
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), default="user")          # "user" or "admin"
    cti_allowance = db.Column(db.Float, default=1000.0)      # annual foreign-currency allowance (TND)
    created_at = db.Column(db.DateTime, default=now)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "email": self.email,
                "role": self.role, "cti_allowance": self.cti_allowance}


class Service(db.Model):
    __tablename__ = "services"
    id = db.Column(db.String(40), primary_key=True)          # e.g. "netflix"
    name = db.Column(db.String(80), nullable=False)
    category = db.Column(db.String(20), nullable=False)      # video | music | ai
    content_focus = db.Column(db.String(20))                 # arabic | international | mixed
    tmdb_provider = db.Column(db.String(80))                 # provider name on TMDB/JustWatch
    website = db.Column(db.String(255))
    plans = db.relationship("Plan", backref="service", cascade="all, delete-orphan")

    def to_dict(self):
        return {"id": self.id, "name": self.name, "category": self.category,
                "content_focus": self.content_focus, "website": self.website}


class Plan(db.Model):
    __tablename__ = "plans"
    id = db.Column(db.Integer, primary_key=True)
    service_id = db.Column(db.String(40), db.ForeignKey("services.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    audience = db.Column(db.String(20), default="individual")  # individual | student | duo | family
    seats = db.Column(db.Integer, default=1)                     # how many people can share it
    price = db.Column(db.Float)                                  # null = not found yet
    currency = db.Column(db.String(3), nullable=False)
    period_months = db.Column(db.Integer, default=1)
    channel = db.Column(db.String(20), default="official")      # official | reseller | telco
    source_url = db.Column(db.String(255))
    verified_on = db.Column(db.String(10))
    status = db.Column(db.String(20), default="to_verify")      # verified | to_verify | to_fill
    notes = db.Column(db.String(255))                            # caveats on the price (conflicting sources...)
    history = db.relationship("PriceHistory", backref="plan", cascade="all, delete-orphan",
                              order_by="PriceHistory.changed_at")


class PriceHistory(db.Model):
    __tablename__ = "price_history"
    id = db.Column(db.Integer, primary_key=True)
    plan_id = db.Column(db.Integer, db.ForeignKey("plans.id"), nullable=False)
    old_price = db.Column(db.Float)
    new_price = db.Column(db.Float)
    currency = db.Column(db.String(3))
    source = db.Column(db.String(40))                            # admin | community_report | seed
    changed_at = db.Column(db.DateTime, default=now)

    def to_dict(self):
        return {"old_price": self.old_price, "new_price": self.new_price, "currency": self.currency,
                "source": self.source, "changed_at": self.changed_at.isoformat()}


class Bundle(db.Model):
    __tablename__ = "bundles"
    id = db.Column(db.Integer, primary_key=True)
    operator = db.Column(db.String(40), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Float)
    currency = db.Column(db.String(3), default="TND")
    period_months = db.Column(db.Integer, default=1)
    includes = db.Column(db.String(255))                         # comma-separated service ids
    extras = db.Column(db.String(255))
    source_url = db.Column(db.String(255))
    verified_on = db.Column(db.String(10))
    status = db.Column(db.String(20))


class UserSubscription(db.Model):
    """A subscription the user actually pays for (their personal wallet)."""
    __tablename__ = "user_subscriptions"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey("plans.id"), nullable=False)
    renewal_day = db.Column(db.Integer, default=1)               # day of month it renews
    payment_route = db.Column(db.String(20), default="card")    # card | reseller | telco
    created_at = db.Column(db.DateTime, default=now)
    plan = db.relationship("Plan")


class SharingGroup(db.Model):
    """Friends sharing one duo/family plan and splitting the cost."""
    __tablename__ = "sharing_groups"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey("plans.id"), nullable=False)
    invite_code = db.Column(db.String(12), unique=True, default=lambda: secrets.token_hex(4))
    created_at = db.Column(db.DateTime, default=now)
    plan = db.relationship("Plan")
    members = db.relationship("GroupMember", backref="group", cascade="all, delete-orphan")


class GroupMember(db.Model):
    __tablename__ = "group_members"
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("sharing_groups.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    joined_at = db.Column(db.DateTime, default=now)
    user = db.relationship("User")
    __table_args__ = (db.UniqueConstraint("group_id", "user_id"),)


class PriceReport(db.Model):
    """Community price report: a user says 'this plan now costs X'. An admin approves or rejects."""
    __tablename__ = "price_reports"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey("plans.id"), nullable=False)
    reported_price = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    evidence_url = db.Column(db.String(255))
    comment = db.Column(db.String(255))
    status = db.Column(db.String(10), default="pending")        # pending | approved | rejected
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now)
    plan = db.relationship("Plan")
    user = db.relationship("User", foreign_keys=[user_id])

    def to_dict(self):
        return {"id": self.id, "plan_id": self.plan_id,
                "plan": f"{self.plan.service.name} - {self.plan.name}",
                "current_price": self.plan.price, "reported_price": self.reported_price,
                "currency": self.currency, "evidence_url": self.evidence_url,
                "comment": self.comment, "status": self.status,
                "reported_by": self.user.name, "created_at": self.created_at.isoformat()}


class ApiKey(db.Model):
    """Developer key for a third-party app. Only a SHA-256 hash is stored; the key is shown once."""
    __tablename__ = "api_keys"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(80), nullable=False)              # the app's name
    prefix = db.Column(db.String(12), nullable=False)            # first characters, to recognise the key
    key_hash = db.Column(db.String(64), unique=True, nullable=False)
    daily_quota = db.Column(db.Integer, default=1000)
    usage_date = db.Column(db.String(10))                        # day the counter below refers to
    usage_today = db.Column(db.Integer, default=0)
    total_requests = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=now)
    last_used_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)

    @staticmethod
    def hash(raw):
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def generate(cls, user_id, name, daily_quota=1000):
        raw = "sw_" + secrets.token_urlsafe(32)
        return cls(user_id=user_id, name=name, prefix=raw[:10], key_hash=cls.hash(raw),
                   daily_quota=daily_quota), raw

    def to_dict(self):
        return {"id": self.id, "name": self.name, "prefix": self.prefix, "daily_quota": self.daily_quota,
                "usage_today": self.usage_today if self.usage_date == now().date().isoformat() else 0,
                "total_requests": self.total_requests, "created_at": self.created_at.isoformat(),
                "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
                "revoked": self.revoked_at is not None}
