"""System-of-record schema. Every table here is owned by the core application."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import DateTime

from .base import Base

Money = Numeric(14, 2)
TS = DateTime(timezone=True)

ROLES = ("policyholder", "agent", "underwriter", "claims_officer", "finance_officer", "admin")


def _in(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Timestamped:
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())


class User(Timestamped, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    active: Mapped[bool] = mapped_column(default=True)
    date_of_birth: Mapped[date | None]
    id_number_encrypted: Mapped[str | None]  # sensitive: never returned in full
    id_number_last4: Mapped[str | None] = mapped_column(String(4))
    identity_verified: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="role"),)


class RefreshToken(Timestamped, Base):
    __tablename__ = "refresh_tokens"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    family: Mapped[str] = mapped_column(String(32), index=True)
    expires_at: Mapped[datetime] = mapped_column(TS)
    revoked_at: Mapped[datetime | None] = mapped_column(TS)


class QuoteRecord(Timestamped, Base):
    __tablename__ = "quotes"
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product: Mapped[str] = mapped_column(String(20))
    rule_version: Mapped[str] = mapped_column(String(30))
    sum_insured: Mapped[Decimal] = mapped_column(Money)
    deductible: Mapped[Decimal] = mapped_column(Money)
    start_date: Mapped[date]
    prior_claims: Mapped[int]
    premium: Mapped[Decimal] = mapped_column(Money)
    tax: Mapped[Decimal] = mapped_column(Money)
    total: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(10))
    reasons: Mapped[list] = mapped_column(JSONB, default=list)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    decision_note: Mapped[str | None] = mapped_column(String(500))
    __table_args__ = (
        CheckConstraint(_in("status", ("OFFERED", "REFERRED", "DECLINED", "ISSUED")),
                        name="status"),
        CheckConstraint("sum_insured > 0 AND premium >= 0", name="amounts"),
    )


class Policy(Timestamped, Base):
    __tablename__ = "policies"
    number: Mapped[str] = mapped_column(String(20), unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    agent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    quote_id: Mapped[int] = mapped_column(ForeignKey("quotes.id"), unique=True)
    previous_policy_id: Mapped[int | None] = mapped_column(
        ForeignKey("policies.id"), unique=True  # a term can be renewed only once
    )
    product: Mapped[str] = mapped_column(String(20))
    start_date: Mapped[date]
    end_date: Mapped[date]
    cover_inception: Mapped[date]
    cancelled_from: Mapped[date | None]
    __table_args__ = (CheckConstraint("end_date > start_date", name="term"),)


class PolicyVersion(Timestamped, Base):
    """Coverage in force from a date. Version 1 is issue; later ones are endorsements."""

    __tablename__ = "policy_versions"
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id"), index=True)
    version: Mapped[int]
    effective_from: Mapped[date]
    rule_version: Mapped[str] = mapped_column(String(30))
    sum_insured: Mapped[Decimal] = mapped_column(Money)
    deductible: Mapped[Decimal] = mapped_column(Money)
    annual_total: Mapped[Decimal] = mapped_column(Money)
    adjustment: Mapped[Decimal] = mapped_column(Money)  # charge (+) or refund (-)
    reason: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("policy_id", "version"),)


class Claim(Timestamped, Base):
    __tablename__ = "claims"
    number: Mapped[str] = mapped_column(String(20), unique=True)
    policy_id: Mapped[int] = mapped_column(ForeignKey("policies.id"), index=True)
    claimant_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    peril: Mapped[str] = mapped_column(String(40))
    incident_date: Mapped[date]
    reported_date: Mapped[date]
    description: Mapped[str] = mapped_column(String(2000))
    circumstances: Mapped[list] = mapped_column(JSONB, default=list)
    claimed_amount: Mapped[Decimal] = mapped_column(Money)
    approved_amount: Mapped[Decimal | None] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(20), index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    version: Mapped[int] = mapped_column(default=1)
    decided_at: Mapped[datetime | None] = mapped_column(TS)
    __mapper_args__ = {"version_id_col": version}
    __table_args__ = (
        CheckConstraint("claimed_amount > 0", name="claimed"),
        CheckConstraint("approved_amount IS NULL OR approved_amount >= 0", name="approved"),
        # The same loss cannot be claimed twice while a claim is still on file.
        Index("uq_claims_open_loss", "policy_id", "peril", "incident_date", unique=True,
              postgresql_where=text("status <> 'WITHDRAWN'")),
    )


class Document(Timestamped, Base):
    __tablename__ = "documents"
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(120))
    content_type: Mapped[str] = mapped_column(String(40))
    size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(64), unique=True)
    __table_args__ = (UniqueConstraint("claim_id", "sha256"),)


class Decision(Timestamped, Base):
    """Assessments, approvals, rejections and appeals. Append-only."""

    __tablename__ = "decisions"
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(10))
    amount: Mapped[Decimal | None] = mapped_column(Money)
    note: Mapped[str] = mapped_column(String(1000))
    __table_args__ = (
        CheckConstraint(_in("kind", ("APPROVE", "REJECT", "APPEAL")), name="kind"),
    )


class Settlement(Timestamped, Base):
    __tablename__ = "settlements"
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id"), unique=True)  # pay once
    amount: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    initiated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    provider_ref: Mapped[str | None] = mapped_column(String(64), unique=True)
    paid_at: Mapped[datetime | None] = mapped_column(TS)
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint(_in("status", ("PENDING", "PAID")), name="status"),
    )


class IdempotencyKey(Timestamped, Base):
    __tablename__ = "idempotency_keys"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    key: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict | None] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("user_id", "key"),)


class WebhookEvent(Timestamped, Base):
    __tablename__ = "webhook_events"
    event_id: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(40))


class Job(Timestamped, Base):
    """Transactional outbox: written with the business change, run by the worker."""

    __tablename__ = "jobs"
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict] = mapped_column(JSONB)
    dedupe_key: Mapped[str] = mapped_column(String(100), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="QUEUED")
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    last_error: Mapped[str | None] = mapped_column(String(300))
    __table_args__ = (
        CheckConstraint(_in("status", ("QUEUED", "DONE", "DEAD")), name="status"),
        Index("ix_jobs_due", "run_after", postgresql_where=text("status = 'QUEUED'")),
    )


class AuditEvent(Timestamped, Base):
    """Immutable history. A database trigger rejects UPDATE, DELETE and TRUNCATE."""

    __tablename__ = "audit_events"
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(50))
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int]
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (Index("ix_audit_entity", "entity", "entity_id"),)
