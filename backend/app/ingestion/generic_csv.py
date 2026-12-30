from decimal import Decimal

from app.ingestion.contracts import CsvInspection, DetectionResult, NormalizedTransaction
from app.ingestion.csv.inspect import inspect_csv_bytes, read_csv_table
from app.ingestion.csv.mapping import CsvMapping
from app.ingestion.csv.normalize import normalize_row


class GenericCsvAdapter:
    name = "generic_csv"
    version = "1"

    def supports(self, *, filename: str, content_type: str, payload: bytes) -> DetectionResult:
        lowered = filename.lower()
        if payload.startswith(b"%PDF") or lowered.endswith(".pdf"):
            return DetectionResult(
                supported=False,
                confidence=Decimal("0"),
                format_name="pdf",
                warnings=["PDF import is Phase 3"],
            )
        csv_name = lowered.endswith(".csv")
        csv_type = content_type in {"text/csv", "application/csv", "application/vnd.ms-excel"}
        if csv_name or csv_type or b"," in payload or b";" in payload:
            return DetectionResult(
                supported=True,
                confidence=Decimal("0.40"),
                format_name="csv",
                warnings=["No bank adapter matched; guided mapping is required"],
            )
        return DetectionResult(
            supported=False,
            confidence=Decimal("0"),
            format_name="unknown",
            warnings=["File is not a supported CSV"],
        )

    def inspect(self, payload: bytes, *, max_rows: int) -> CsvInspection:
        return inspect_csv_bytes(payload, max_rows=max_rows)

    def parse(
        self, payload: bytes, encoding: str, delimiter: str
    ) -> tuple[list[str], list[list[str]]]:
        return read_csv_table(payload, encoding, delimiter)

    def normalize(
        self,
        headers: list[str],
        rows: list[list[str]],
        mapping: CsvMapping,
        account_currency: str,
    ) -> list[NormalizedTransaction]:
        return [
            normalize_row(
                headers=headers,
                row=row,
                source_row_number=index,
                mapping=mapping,
                account_currency=account_currency,
            )
            for index, row in enumerate(rows, start=2)
        ]
