import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.schemas.money import MoneyStr


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    import_batch_id: uuid.UUID | None
    transaction_date: date
    booking_date: date | None
    description_original: str
    merchant_normalized: str | None
    amount: MoneyStr
    currency: str
    transaction_type: str
    category_id: uuid.UUID | None
    is_internal_transfer: bool
    transfer_group_id: uuid.UUID | None
    status: str
    source_reference: str | None
    categorization_source: str | None
    categorization_confidence: Decimal | None
    created_at: datetime
    updated_at: datetime


class TransactionCategoryUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    clear_category: bool = False
    save_rule: bool = False
