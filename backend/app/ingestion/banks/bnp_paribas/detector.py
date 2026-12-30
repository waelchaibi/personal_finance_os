from __future__ import annotations

import re
from decimal import Decimal

import pymupdf

from app.ingestion.contracts import DetectionResult
from app.ingestion.pdf.layout import cluster_rows, words_from_page


def detect_bnp_paribas(pages: list[pymupdf.Page]) -> DetectionResult:
    if not pages:
        return DetectionResult(
            supported=False,
            confidence=Decimal("0"),
            format_name="pdf",
            warnings=["PDF has no pages"],
        )
    first_text = pages[0].get_text("text").upper()
    markers = ("BNP" in first_text and "PARIBAS" in first_text) or "BNP PARIBAS" in first_text
    header_found = False
    for page in pages:
        for row in cluster_rows(words_from_page(page)):
            joined = " ".join(word.text for word in row.words)
            if re.search(r"D[ÉE]BIT", joined, re.IGNORECASE) and re.search(
                r"CR[ÉE]DIT", joined, re.IGNORECASE
            ):
                if any(word.text.lower().startswith("nature") for word in row.words) or any(
                    400 < word.x0 < 520 for word in row.words
                ):
                    header_found = True
                    break
        if header_found:
            break
    if markers and header_found:
        return DetectionResult(
            supported=True,
            confidence=Decimal("0.92"),
            format_name="bnp_paribas_pdf",
            warnings=[],
        )
    if markers:
        return DetectionResult(
            supported=True,
            confidence=Decimal("0.70"),
            format_name="bnp_paribas_pdf",
            warnings=["BNP markers found but transaction header row was not detected"],
        )
    return DetectionResult(
        supported=False,
        confidence=Decimal("0.10"),
        format_name="pdf",
        warnings=["Document does not look like a supported BNP Paribas statement"],
    )