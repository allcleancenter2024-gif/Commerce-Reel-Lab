"""Initial authenticated project storage."""

import sqlalchemy as sa
from alembic import op

revision = "0001_projects"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "app_users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False, unique=True),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("char_length(display_name) BETWEEN 1 AND 100", name="ck_user_name"),
        sa.CheckConstraint("char_length(token_digest) = 64", name="ck_user_digest"),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner", sa.Uuid(), sa.ForeignKey("app_users.id", ondelete="RESTRICT"), nullable=False
        ),
        sa.Column("locale", sa.String(10), nullable=False),
        sa.Column("target_duration_ms", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("status", sa.String(32), server_default="draft", nullable=False),
        sa.Column("budget_limit_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("target_duration_ms IN (15000, 30000)", name="ck_project_duration"),
        sa.CheckConstraint("budget_limit_minor >= 0", name="ck_project_budget"),
        sa.CheckConstraint("revision >= 1", name="ck_project_revision"),
        sa.CheckConstraint("locale IN ('ko-KR', 'en-US')", name="ck_project_locale"),
        sa.CheckConstraint("currency IN ('KRW', 'USD', 'EUR', 'JPY')", name="ck_project_currency"),
        sa.CheckConstraint(
            "status IN ('draft', 'facts_verified', 'storyboard_approved', 'generating', "
            "'rendered', 'qa_passed', 'export_approved', 'exported')",
            name="ck_project_status",
        ),
    )
    op.create_index("ix_projects_owner_created", "projects", ["owner", "created_at", "id"])


def downgrade():
    op.drop_index("ix_projects_owner_created", table_name="projects")
    op.drop_table("projects")
    op.drop_table("app_users")
