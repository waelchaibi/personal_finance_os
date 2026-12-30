import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.schemas.money import MoneyStr


class DescriptionRepairCandidate(BaseModel):
    transaction_id: uuid.UUID
    import_batch_id: uuid.UUID
    source_row_number: int
    transaction_date: date
    amount: MoneyStr
    current_description: str
    repaired_description: str


class DescriptionRepairResult(BaseModel):
    candidate_count: int
    changed_count: int
    unchanged_count: int
    unmatched_count: int
    applied: bool
    candidates: list[DescriptionRepairCandidate]


class DescriptionRepairApply(BaseModel):
    confirm: bool = False


class DescriptionRepairAuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transaction_id: uuid.UUID
    import_batch_id: uuid.UUID
    previous_description: str
    repaired_description: str
    previous_deduplication_hash: str | None
    repaired_deduplication_hash: str
