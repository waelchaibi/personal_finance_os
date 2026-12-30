from __future__ import annotations

from decimal import Decimal

import pymupdf

from app.ingestion.banks.bnp_paribas import ADAPTER_VERSION, MIN_DETECTION_CONFIDENCE
from app.ingestion.banks.bnp_paribas.detector import detect_bnp_paribas
from app.ingestion.banks.bnp_paribas.parser import BnpParseResult, parse_bnp_statement
from app.ingestion.contracts import DetectionResult, NormalizedTransaction, PdfAdapterParseResult
from app.ingestion.pdf.extract import ExtractedPdf


class BnpParibasPdfAdapter:
    name = "bnp_paribas_pdf"
    version = ADAPTER_VERSION

    def supports(self, pages: list[pymupdf.Page]) -> DetectionResult:
        return detect_bnp_paribas(pages)

    def parse(self, pages: list[pymupdf.Page]) -> BnpParseResult:
        return parse_bnp_statement(pages)

    def to_adapter_result(
        self, parsed: BnpParseResult, *, currency: str, ocr_derived: bool
    ) -> PdfAdapterParseResult:
        rows: list[NormalizedTransaction] = []
        for item in parsed.rows:
            warnings = list(item.warnings)
            if ocr_derived:
                warnings.append("ocr_derived")
            if not item.valid:
                quality_flag = "low"
            elif ocr_derived:
                quality_flag = "ocr"
            else:
                quality_flag = "high"
            rows.append(
                NormalizedTransaction(
                    source_row_number=item.source_row_number,
                    raw_cells=[
                        str(item.source_page),
                        item.description_original or "",
                        str(item.amount) if item.amount is not None else "",
                    ],
                    transaction_date=item.transaction_date,
                    booking_date=item.booking_date,
                    description_original=item.description_original,
                    amount=item.amount,
                    currency=currency,
                    source_reference=None,
                    warnings=warnings,
                    valid=item.valid,
                    source_page=item.source_page,
                    source_snippet=item.source_snippet,
                    extraction_quality=quality_flag,
                )
            )
        confidence = Decimal("0.90") if rows and all(row.valid for row in rows) else Decimal("0.55")
        if parsed.parse_warnings:
            confidence = min(confidence, Decimal("0.50"))
        return PdfAdapterParseResult(
            rows=rows,
            confidence=confidence,
            adapter_warnings=parsed.parse_warnings,
            reconciliation=parsed.reconciliation,
        )


def parse_with_bnp_adapter(
    extraction: ExtractedPdf, *, currency: str
) -> tuple[DetectionResult, PdfAdapterParseResult | None]:
    adapter = BnpParibasPdfAdapter()
    detection = adapter.supports(extraction.pages)
    if not detection.supported or detection.confidence < Decimal(MIN_DETECTION_CONFIDENCE):
        return detection, None
    parsed = adapter.parse(extraction.pages)
    ocr_derived = extraction.method == "ocrmypdf"
    return detection, adapter.to_adapter_result(parsed, currency=currency, ocr_derived=ocr_derived)