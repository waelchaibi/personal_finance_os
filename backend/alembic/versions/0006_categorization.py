"""Categorization preview fields and user rules.

Revision ID: 0006_categorization
Revises: 0005_analytics_balances
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_categorization"
down_revision: str | None = "0005_analytics_balances"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "import_rows", sa.Column("merchant_normalized", sa.String(length=200), nullable=True)
    )
    op.add_column(
        "import_rows", sa.Column("categorization_source", sa.String(length=50), nullable=True)
    )
    op.add_column(
        "import_rows",
        sa.Column("categorization_confidence", sa.Numeric(precision=5, scale=4), nullable=True),
    )
    op.create_table(
        "categorization_rules",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("pattern", sa.String(length=200), nullable=False),
        sa.Column("match_field", sa.String(length=20), nullable=False),
        sa.Column("match_type", sa.String(length=20), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["category_id", "user_id"],
            ["categories.id", "categories.user_id"],
            name="fk_categorization_rules_category_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="uq_categorization_rules_id_user_id"),
        sa.UniqueConstraint(
            "user_id",
            "match_field",
            "match_type",
            "pattern",
            name="uq_categorization_rules_user_pattern",
        ),
    )
    op.create_index(
        op.f("ix_categorization_rules_user_id"),
        "categorization_rules",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_categorization_rules_user_id"), table_name="categorization_rules")
    op.drop_table("categorization_rules")
    op.drop_column("import_rows", "categorization_confidence")
    op.drop_column("import_rows", "categorization_source")
    op.drop_column("import_rows", "merchant_normalized")
