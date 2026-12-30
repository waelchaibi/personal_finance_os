import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.money import MoneyStr


class ImportRowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    import_batch_id: uuid.UUID
    source_row_number: int
    raw_cells: list[str]
    transaction_date: date | None
    booking_date: date | None
    description_original: str | None
    amount: MoneyStr | None
    currency: str | None
    source_reference: str | None
    category_id: uuid.UUID | None
    merchant_normalized: str | None = None
    categorization_source: str | None = None
    categorization_confidence: Decimal | None = None
    warnings: list[str]
    duplicate_status: str
    similar_transaction_id: uuid.UUID | None
    review_status: str
    source_page: int | None = None
    source_snippet: str | None = None
    extraction_quality: str | None = None


class ImportRowUpdate(BaseModel):
    transaction_date: date | None = None
    booking_date: date | None = None
    description_original: str | None = Field(default=None, max_length=500)
    amount: str | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    category_id: uuid.UUID | None = None
    review_status: str | None = None
    clear_category: bool = False
    save_rule: bool = False
