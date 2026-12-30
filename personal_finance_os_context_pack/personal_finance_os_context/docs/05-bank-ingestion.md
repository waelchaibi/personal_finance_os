# 05 — Bank Ingestion: BNP First, Adapter-Based

## Goal
Support BNP Paribas France first, while keeping ingestion bank-agnostic. PDF and CSV are first-class inputs. BNP formats may vary by account/product, export route, document version, language, period, and whether PDF is text-based or scanned.

## CSV path
- Detect encoding and delimiter.
- Inspect headers and sample rows.
- Map columns through bank adapter or guided mapping UI.
- Parse dates, amount signs, decimal separators and currency.
- Preview and validate before commit.

## Text PDF path
- Extract text and layout using PyMuPDF.
- Prefer layout-aware parsing over fragile line splitting.
- Identify transaction columns and page continuation.
- Retain page references and source snippets.

## Scanned PDF path
- Detect little/no extractable text.
- OCR locally using OCRmyPDF/Tesseract.
- Parse OCR output.
- Flag OCR-derived rows for review.

## BNP adapter
Create `ingestion/banks/bnp_paribas/`. It detects likely BNP metadata, parses known layouts, normalizes debit/credit and signed amounts, handles page continuation, preserves original descriptions and page provenance, and emits warnings for unknown layouts. Never put BNP-specific logic in generic transaction services.

## Generic fallback
If no adapter confidently recognizes a document, do not force a parser. Offer guided CSV mapping; for PDFs show extracted text/manual review or report unsupported layout. Never silently discard rows.

## Preview
Show date, description, amount/debit/credit, currency, inferred category, source page and warnings. Ambiguous signs/dates, low OCR quality and duplicate candidates require review. Confidence thresholds must be evaluated against samples, not guessed.

## Test corpus
Use synthetic known-answer statements plus redacted BNP samples: multiple periods, multi-page, date/amount variations, text PDFs, scanned PDFs and CSV exports. Never commit unredacted statements to public source control.

## Security
Validate file content and extension, enforce size/page limits, store outside public web root, use random storage keys, restrict access to owner, avoid logging statement contents/account identifiers, define deletion/retention, and do not send raw statements to third-party LLMs by default.

## Completion definition
“BNP supported” means documented, tested sample layouts and reconciliation tests. It does not guarantee every BNP document variation.
