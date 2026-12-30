import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ImportRow(Base):
    __tablename__ = "import_rows"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_import_rows_id_user_id"),
        UniqueConstraint(
            "import_batch_id",
            "source_row_number",
            name="uq_import_rows_batch_source_row",
        ),
        ForeignKeyConstraint(
            ["import_batch_id", "user_id"],
            ["import_batches.id", "import_batches.user_id"],
            name="fk_import_rows_batch_user",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["category_id", "user_id"],
            ["categories.id", "categories.user_id"],
            name="fk_import_rows_category_user",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    import_batch_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_cells: Mapped[str] = mapped_column(Text, nullable=False)
    transaction_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    booking_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    description_original: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    merchant_normalized: Mapped[str | None] = mapped_column(String(200), nullable=True)
    categorization_source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    categorization_confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    warnings: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    duplicate_status: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    similar_transaction_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    deduplication_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_snippet: Mapped[str | None] = mapped_column(String(200), nullable=True)
    extraction_quality: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
