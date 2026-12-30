import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategorizationRuleCreate(BaseModel):
    category_id: uuid.UUID
    pattern: str = Field(min_length=1, max_length=200)
    match_field: str = "merchant"
    match_type: str = "contains"
    priority: int = 100


class CategorizationRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category_id: uuid.UUID
    pattern: str
    match_field: str
    match_type: str
    priority: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RecategorizeCandidate(BaseModel):
    transaction_id: uuid.UUID
    description_original: str
    merchant_normalized: str | None
    suggested_category_id: uuid.UUID | None
    categorization_source: str | None
    needs_review: bool
    warning: str | None


class RecategorizeResult(BaseModel):
    candidate_count: int
    categorized_count: int
    needs_review_count: int
    remain_uncategorized_count: int
    skipped_protected_count: int
    candidates: list[RecategorizeCandidate]
