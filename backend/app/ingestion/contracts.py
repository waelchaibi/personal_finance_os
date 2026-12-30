from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class DetectionResult:
    supported: bool
    confidence: Decimal
    format_name: str
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CsvInspection:
    encoding: str
    delimiter: str
    headers: list[str]
    sample_rows: list[list[str]]
    row_count: int


@dataclass(frozen=True)
class NormalizedTransaction:
    source_row_number: int
    raw_cells: list[str]
    transaction_date: date | None
    booking_date: date | None
    description_original: str | None
    amount: Decimal | None
    currency: str | None
    source_reference: str | None
    warnings: list[str]
    valid: bool
