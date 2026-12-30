from __future__ import annotations

from dataclasses import dataclass

from app.ingestion.pdf.extract import count_extractable_chars, open_pdf_document


@dataclass(frozen=True)
class PdfKind:
    is_pdf: bool
    page_count: int
    likely_scanned: bool
    chars_per_page: list[int]


MIN_CHARS_PER_PAGE_FOR_TEXT = 80


def classify_pdf(payload: bytes, *, max_pages: int) -> PdfKind:
    if not payload.startswith(b"%PDF"):
        return PdfKind(is_pdf=False, page_count=0, likely_scanned=False, chars_per_page=[])
    doc = open_pdf_document(payload)
    try:
        if doc.page_count > max_pages:
            raise ValueError(f"PDF exceeds the {max_pages}-page limit")
        chars_per_page = [count_extractable_chars(doc[i]) for i in range(doc.page_count)]
        likely_scanned = doc.page_count > 0 and all(
            count < MIN_CHARS_PER_PAGE_FOR_TEXT for count in chars_per_page
        )
        return PdfKind(
            is_pdf=True,
            page_count=doc.page_count,
            likely_scanned=likely_scanned,
            chars_per_page=chars_per_page,
        )
    finally:
        doc.close()