import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.ingestion.csv.mapping import CsvMapping
from app.schemas.import_row import ImportRowRead


class ImportPdfReconciliationRead(BaseModel):
    opening_balance: str | None = None
    closing_balance: str | None = None
    movements_total: str | None = None
    balances_reconcile: bool | None = None
    warnings: list[str] = Field(default_factory=list)
    opening_as_of: str | None = None
    closing_as_of: str | None = None


class ImportPdfContextRead(BaseModel):
    extracted_text: str
    reconciliation: ImportPdfReconciliationRead | None = None


class ImportInspectionRead(BaseModel):
    encoding: str
    delimiter: str
    headers: list[str]
    sample_rows: list[list[str]]
    row_count: int


class ImportBatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    account_id: uuid.UUID
    document_id: uuid.UUID | None
    source_type: str
    adapter_name: str | None
    adapter_version: str | None
    status: str
    row_count: int
    imported_count: int
    skipped_duplicate_count: int
    invalid_count: int
    error_summary: str | None
    detected_encoding: str | None
    detected_delimiter: str | None
    original_filename: str | None = None
    reused: bool = False
    inspection: ImportInspectionRead | None = None
    pdf_context: ImportPdfContextRead | None = None
    created_at: datetime
    updated_at: datetime


class ImportPreviewRead(BaseModel):
    batch: ImportBatchRead
    rows: list[ImportRowRead]


class ImportCommitRead(BaseModel):
    batch: ImportBatchRead
    imported_count: int
    skipped_duplicate_count: int
    transaction_ids: list[uuid.UUID] = Field(default_factory=list)


CsvMappingRequest = CsvMapping
