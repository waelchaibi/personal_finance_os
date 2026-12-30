"""Phase 4 recorded statement balances and opening as-of date.

Revision ID: 0005_analytics_balances
Revises: 0004_pdf_import
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_analytics_balances"
down_revision: str | None = "0004_pdf_import"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("opening_balance_as_of", sa.Date(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("recorded_opening_balance", sa.Numeric(precision=14, scale=2), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("recorded_closing_balance", sa.Numeric(precision=14, scale=2), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("recorded_opening_as_of", sa.Date(), nullable=True),
    )
    op.add_column(
        "documents",
        sa.Column("recorded_closing_as_of", sa.Date(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("documents", "recorded_closing_as_of")
    op.drop_column("documents", "recorded_opening_as_of")
    op.drop_column("documents", "recorded_closing_balance")
    op.drop_column("documents", "recorded_opening_balance")
    op.drop_column("accounts", "opening_balance_as_of")
