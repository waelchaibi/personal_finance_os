from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class ExtractedPdf:
    payload: bytes
    method: str
    page_count: int
    pages: list[pymupdf.Page]
    _document: pymupdf.Document

    def close(self) -> None:
        self._document.close()


def open_pdf_document(payload: bytes) -> pymupdf.Document:
    return pymupdf.open(stream=payload, filetype="pdf")


def count_extractable_chars(page: pymupdf.Page) -> int:
    return len(page.get_text("text").strip())


def extract_pdf(payload: bytes, *, likely_scanned: bool) -> ExtractedPdf:
    working = payload
    method = "pymupdf"
    if likely_scanned:
        working = _ocr_payload(payload)
        method = "ocrmypdf"
    doc = open_pdf_document(working)
    pages: list[pymupdf.Page] = [doc[i] for i in range(doc.page_count)]
    return ExtractedPdf(
        payload=working,
        method=method,
        page_count=doc.page_count,
        pages=pages,
        _document=doc,
    )


def joined_text(pages: list[pymupdf.Page], *, max_chars: int = 50_000) -> str:
    parts: list[str] = []
    remaining = max_chars
    for page in pages:
        text = page.get_text("text")
        if remaining <= 0:
            break
        if len(text) > remaining:
            parts.append(text[:remaining])
            remaining = 0
        else:
            parts.append(text)
            remaining -= len(text)
    return "\n".join(parts)


def _ocr_payload(payload: bytes) -> bytes:
    import ocrmypdf

    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "input.pdf"
        dest = Path(tmp) / "output.pdf"
        source.write_bytes(payload)
        ocrmypdf.ocr(
            source,
            dest,
            skip_text=True,
            language="fra",
            progress_bar=False,
        )
        return dest.read_bytes()