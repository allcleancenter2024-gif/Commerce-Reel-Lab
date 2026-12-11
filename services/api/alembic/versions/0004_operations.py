"""Reserve bounded local render storage."""

import sqlalchemy as sa
from alembic import op

revision = "0004_operations"
down_revision = "0003_editing"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "jobs",
        sa.Column("reserved_storage_bytes", sa.BigInteger(), nullable=False, server_default="0"),
    )
    op.create_check_constraint("ck_job_storage", "jobs", "reserved_storage_bytes >= 0")


def downgrade():
    op.drop_constraint("ck_job_storage", "jobs", type_="check")
    op.drop_column("jobs", "reserved_storage_bytes")
