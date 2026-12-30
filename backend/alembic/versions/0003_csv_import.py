"""Phase 2 CSV import preview rows.

Revision ID: 0003_csv_import
Revises: 0002_ledger
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_csv_import"
down_revision: str | None = "0002_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "import_batches", sa.Column("detected_encoding", sa.String(length=40), nullable=True)
    )
    op.add_column(
        "import_batches", sa.Column("detected_delimiter", sa.String(length=8), nullable=True)
    )
    op.add_column("import_batches", sa.Column("mapping_json", sa.Text(), nullable=True))
    op.add_column(
        "import_batches",
        sa.Column("imported_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "import_batches",
        sa.Column("skipped_duplicate_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "import_batches",
        sa.Column("invalid_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_table(
        "import_rows",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("import_batch_id", sa.Uuid(), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("raw_cells", sa.Text(), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=True),
        sa.Column("booking_date", sa.Date(), nullable=True),
        sa.Column("description_original", sa.String(length=500), nullable=True),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("source_reference", sa.String(length=200), nullable=True),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("warnings", sa.Text(), nullable=False),
        sa.Column("duplicate_status", sa.String(length=20), nullable=False),
        sa.Column("similar_transaction_id", sa.Uuid(), nullable=True),
        sa.Column("review_status", sa.String(length=20), nullable=False),
        sa.Column("deduplication_hash", sa.String(length=128), nullable=True),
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
            ["import_batch_id", "user_id"],
            ["import_batches.id", "import_batches.user_id"],
            name="fk_import_rows_batch_user",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["category_id", "user_id"],
            ["categories.id", "categories.user_id"],
            name="fk_import_rows_category_user",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("id", "user_id", name="uq_import_rows_id_user_id"),
        sa.UniqueConstraint(
            "import_batch_id",
            "source_row_number",
            name="uq_import_rows_batch_source_row",
        ),
    )
    op.create_index(op.f("ix_import_rows_user_id"), "import_rows", ["user_id"], unique=False)
    op.create_index(
        op.f("ix_import_rows_import_batch_id"), "import_rows", ["import_batch_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_import_rows_import_batch_id"), table_name="import_rows")
    op.drop_index(op.f("ix_import_rows_user_id"), table_name="import_rows")
    op.drop_table("import_rows")
    op.drop_column("import_batches", "invalid_count")
    op.drop_column("import_batches", "skipped_duplicate_count")
    op.drop_column("import_batches", "imported_count")
    op.drop_column("import_batches", "mapping_json")
    op.drop_column("import_batches", "detected_delimiter")
    op.drop_column("import_batches", "detected_encoding")
