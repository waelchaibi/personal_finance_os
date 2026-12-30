"""Audit trail for confirmed PDF description repairs.

Revision ID: 0007_description_repair
Revises: 0006_categorization
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_description_repair"
down_revision: str | None = "0006_categorization"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "description_repair_audits",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("transaction_id", sa.Uuid(), nullable=False),
        sa.Column("import_batch_id", sa.Uuid(), nullable=False),
        sa.Column("previous_description", sa.String(length=500), nullable=False),
        sa.Column("repaired_description", sa.String(length=500), nullable=False),
        sa.Column("previous_deduplication_hash", sa.String(length=128), nullable=True),
        sa.Column("repaired_deduplication_hash", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_description_repair_audits_transaction_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id"],
            ["import_batches.id"],
            name="fk_description_repair_audits_import_batch_id",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="uq_description_repair_audits_id_user_id"),
    )
    op.create_index(
        op.f("ix_description_repair_audits_user_id"),
        "description_repair_audits",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_description_repair_audits_transaction_id"),
        "description_repair_audits",
        ["transaction_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_description_repair_audits_transaction_id"),
        table_name="description_repair_audits",
    )
    op.drop_index(
        op.f("ix_description_repair_audits_user_id"),
        table_name="description_repair_audits",
    )
    op.drop_table("description_repair_audits")
