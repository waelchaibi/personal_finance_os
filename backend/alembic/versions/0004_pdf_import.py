"""Phase 3 PDF import provenance on preview rows.

Revision ID: 0004_pdf_import
Revises: 0003_csv_import
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_pdf_import"
down_revision: str | None = "0003_csv_import"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("import_rows", sa.Column("source_page", sa.Integer(), nullable=True))
    op.add_column(
        "import_rows", sa.Column("source_snippet", sa.String(length=200), nullable=True)
    )
    op.add_column(
        "import_rows", sa.Column("extraction_quality", sa.String(length=30), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("import_rows", "extraction_quality")
    op.drop_column("import_rows", "source_snippet")
    op.drop_column("import_rows", "source_page")