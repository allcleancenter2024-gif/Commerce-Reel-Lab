from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA_REVISION = "0004_operations"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "app_users"
    __table_args__ = (
        CheckConstraint("char_length(display_name) BETWEEN 1 AND 100", name="ck_user_name"),
        CheckConstraint("char_length(token_digest) = 64", name="ck_user_digest"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    display_name: Mapped[str] = mapped_column(String(100))
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("target_duration_ms IN (15000, 30000)", name="ck_project_duration"),
        CheckConstraint("budget_limit_minor >= 0", name="ck_project_budget"),
        CheckConstraint("revision >= 1", name="ck_project_revision"),
        CheckConstraint("locale IN ('ko-KR', 'en-US')", name="ck_project_locale"),
        CheckConstraint("currency IN ('KRW', 'USD', 'EUR', 'JPY')", name="ck_project_currency"),
        CheckConstraint(
            "status IN ('draft', 'facts_verified', 'storyboard_approved', 'generating', "
            "'rendered', 'qa_passed', 'export_approved', 'exported')",
            name="ck_project_status",
        ),
        Index("ix_projects_owner_created", "owner", "created_at", "id"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    owner: Mapped[UUID] = mapped_column(ForeignKey("app_users.id", ondelete="RESTRICT"))
    locale: Mapped[str] = mapped_column(String(10))
    target_duration_ms: Mapped[int] = mapped_column()
    revision: Mapped[int] = mapped_column(default=1, server_default="1")
    status: Mapped[str] = mapped_column(String(32), default="draft", server_default="draft")
    budget_limit_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint("duration_ms >= 0 AND size_bytes > 0", name="ck_asset_size"),
        CheckConstraint(
            "rights_status IN ('pending','approved','revoked')", name="ck_asset_rights"
        ),
        CheckConstraint("char_length(hash) = 64", name="ck_asset_hash"),
        UniqueConstraint("id", "project_id", name="uq_asset_project"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    hash: Mapped[str] = mapped_column(String(64))
    mime: Mapped[str] = mapped_column(String(100))
    duration_ms: Mapped[int] = mapped_column()
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(Text)
    rights_basis: Mapped[str] = mapped_column(Text)
    rights_status: Mapped[str] = mapped_column(String(16), default="pending")
    consent_ref: Mapped[str | None] = mapped_column(Text)
    uri: Mapped[str] = mapped_column(Text)
    probe_data: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("project_id", "sku", name="uq_product_sku"),
        UniqueConstraint("id", "project_id", name="uq_product_project"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    sku: Mapped[str] = mapped_column(String(100))
    specs: Mapped[dict] = mapped_column(JSONB)
    source_ref: Mapped[str] = mapped_column(Text)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        ForeignKeyConstraint(["product_id", "project_id"], ["products.id", "products.project_id"]),
        CheckConstraint("status IN ('draft','approved','revoked')", name="ck_claim_status"),
        CheckConstraint(
            "(status = 'approved' AND approved_by IS NOT NULL AND approved_at IS NOT NULL) "
            "OR (status <> 'approved' AND approved_by IS NULL AND approved_at IS NULL)",
            name="ck_claim_approval",
        ),
    )
    claim_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    product_id: Mapped[UUID] = mapped_column()
    text: Mapped[str] = mapped_column(Text)
    evidence_ref: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default="draft")
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("app_users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    revision: Mapped[int] = mapped_column()
    actor: Mapped[UUID | None] = mapped_column(ForeignKey("app_users.id"))
    kind: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[UUID] = mapped_column()
    details: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("request_hash", "project_id", "revision", "kind", name="uq_job_request"),
        CheckConstraint(
            "status IN ('queued','submitting','submitted','running','succeeded',"
            "'failed','cancelled','submission_unknown')",
            name="ck_job_status",
        ),
        CheckConstraint(
            "reserved_cost >= 0 AND (actual_cost IS NULL OR actual_cost >= 0)", name="ck_job_cost"
        ),
        CheckConstraint("attempt >= 0 AND attempt <= 3", name="ck_job_attempt"),
        CheckConstraint("reserved_storage_bytes >= 0", name="ck_job_storage"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    revision: Mapped[int] = mapped_column()
    kind: Mapped[str] = mapped_column(String(32))
    provider: Mapped[str] = mapped_column(String(32), default="mock")
    model: Mapped[str] = mapped_column(String(60), default="mock-probe-v1")
    request_hash: Mapped[str] = mapped_column(String(64))
    operation_id: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    attempt: Mapped[int] = mapped_column(default=0)
    reserved_cost: Mapped[int] = mapped_column(BigInteger)
    reserved_storage_bytes: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    actual_cost: Mapped[int | None] = mapped_column(BigInteger)
    error_code: Mapped[str | None] = mapped_column(String(60))
    input_data: Mapped[dict] = mapped_column(JSONB)
    result: Mapped[dict | None] = mapped_column(JSONB)
    lease_token: Mapped[UUID | None] = mapped_column()
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def cost_source(self):
        return "local" if self.provider == "local" else "mock"


class Outbox(Base):
    __tablename__ = "outbox"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id"), unique=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CostEntry(Base):
    __tablename__ = "cost_entries"
    __table_args__ = (
        CheckConstraint("amount_minor >= 0", name="ck_cost_amount"),
        CheckConstraint("kind IN ('reserve','release','settle')", name="ck_cost_kind"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id"))
    currency: Mapped[str] = mapped_column(String(3))
    kind: Mapped[str] = mapped_column(String(16))
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    source: Mapped[str] = mapped_column(String(16), default="mock")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocumentSnapshot(Base):
    __tablename__ = "document_snapshots"
    __table_args__ = (
        UniqueConstraint("project_id", "revision", name="uq_snapshot_revision"),
        UniqueConstraint("id", "project_id", name="uq_snapshot_project"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    revision: Mapped[int] = mapped_column()
    parent_id: Mapped[UUID | None] = mapped_column(ForeignKey("document_snapshots.id"))
    content: Mapped[dict] = mapped_column(JSONB)
    content_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocumentHead(Base):
    __tablename__ = "document_heads"
    __table_args__ = (
        ForeignKeyConstraint(
            ["snapshot_id", "project_id"],
            ["document_snapshots.id", "document_snapshots.project_id"],
        ),
    )
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    snapshot_id: Mapped[UUID] = mapped_column()
    undo_ids: Mapped[list] = mapped_column(JSONB, default=list)
    redo_ids: Mapped[list] = mapped_column(JSONB, default=list)


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "stage IN ('facts_verified','storyboard_approved','qa_passed','export_approved')",
            name="ck_approval_stage",
        ),
        Index(
            "uq_active_approval",
            "project_id",
            "revision",
            "stage",
            unique=True,
            postgresql_where=text("invalidated_at IS NULL"),
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    revision: Mapped[int] = mapped_column()
    stage: Mapped[str] = mapped_column(String(32))
    actor: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    checks: Mapped[dict] = mapped_column(JSONB)
    job_id: Mapped[UUID | None] = mapped_column(ForeignKey("jobs.id"))
    invalidated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RenderArtifact(Base):
    __tablename__ = "render_artifacts"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id"), unique=True)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    revision: Mapped[int] = mapped_column()
    snapshot_id: Mapped[UUID] = mapped_column(ForeignKey("document_snapshots.id"))
    files: Mapped[dict] = mapped_column(JSONB)
    source_hashes: Mapped[dict] = mapped_column(JSONB)
    qa: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Export(Base):
    __tablename__ = "exports"
    __table_args__ = (
        UniqueConstraint("project_id", "artifact_id", "revision", name="uq_export_artifact"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), index=True)
    artifact_id: Mapped[UUID] = mapped_column(ForeignKey("render_artifacts.id"))
    revision: Mapped[int] = mapped_column()
    file_hash: Mapped[str] = mapped_column(String(64))
    profile: Mapped[str] = mapped_column(String(40))
    actor: Mapped[UUID] = mapped_column(ForeignKey("app_users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
