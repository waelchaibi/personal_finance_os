import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DescriptionRepairAudit(Base):
    __tablename__ = "description_repair_audits"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_description_repair_audits_id_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    import_batch_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("import_batches.id", ondelete="RESTRICT"), nullable=False
    )
    previous_description: Mapped[str] = mapped_column(String(500), nullable=False)
    repaired_description: Mapped[str] = mapped_column(String(500), nullable=False)
    previous_deduplication_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    repaired_deduplication_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
