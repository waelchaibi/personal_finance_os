import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.money import MoneyStr


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    institution_name: str
    account_name: str
    account_type: str
    currency: str
    masked_external_reference: str | None
    opening_balance: MoneyStr | None
    opening_balance_as_of: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
