from __future__ import annotations

import hashlib
import json
import uuid
from decimal import Decimal
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.money import as_money
from app.ingestion.banks.bnp_paribas.adapter import parse_with_bnp_adapter
from app.ingestion.contracts import NormalizedTransaction
from app.ingestion.csv.inspect import CsvInspectError
from app.ingestion.csv.mapping import CsvMapping
from app.ingestion.dedup import find_similar_transaction, fingerprint
from app.ingestion.pdf.detect import classify_pdf
from app.ingestion.pdf.extract import extract_pdf, joined_text
from app.ingestion.registry import select_csv_adapter, select_pdf_adapter
from app.models.document import Document
from app.models.import_batch import ImportBatch
from app.models.import_row import ImportRow
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.documents import DocumentRepository
from app.repositories.import_batches import ImportBatchRepository
from app.repositories.import_rows import ImportRowRepository
from app.repositories.transactions import TransactionRepository
from app.schemas.import_batch import (
    ImportBatchRead,
    ImportInspectionRead,
    ImportPdfContextRead,
    ImportPdfReconciliationRead,
)
from app.schemas.import_row import ImportRowRead, ImportRowUpdate
from app.services.categorization.confidence import MANUAL_CONFIDENCE
from app.services.categorization.service import CategorizationService


class ImportError(ValueError):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _json_list(value: str) -> list[str]:
    loaded = json.loads(value)
    if not isinstance(loaded, list):
        return []
    return [str(item) for item in loaded]


class ImportService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._accounts = AccountRepository(session)
        self._categories = CategoryRepository(session)
        self._documents = DocumentRepository(session)
        self._batches = ImportBatchRepository(session)
        self._rows = ImportRowRepository(session)
        self._transactions = TransactionRepository(session)
        self._categorization = CategorizationService(session)
        self._settings = get_settings()

    def list_batches(self, user_id: uuid.UUID) -> list[ImportBatchRead]:
        return [self._batch_read(batch) for batch in self._batches.list_for_user(user_id)]

    def get_batch(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> ImportBatchRead | None:
        batch = self._batches.get_for_user(user_id, batch_id)
        if batch is None:
            return None
        return self._batch_read(batch, include_inspection=True)

    def get_preview(
        self, user_id: uuid.UUID, batch_id: uuid.UUID
    ) -> tuple[ImportBatchRead, list[ImportRowRead]] | None:
        batch = self._batches.get_for_user(user_id, batch_id)
        if batch is None:
            return None
        rows = [self._row_read(row) for row in self._rows.list_for_batch(user_id, batch_id)]
        return self._batch_read(batch, include_inspection=True), rows

    def upload_csv(
        self,
        user: User,
        *,
        account_id: uuid.UUID,
        filename: str,
        content_type: str,
        payload: bytes,
    ) -> ImportBatchRead:
        account = self._accounts.get_for_user(user.id, account_id)
        if account is None:
            raise ImportError("Account not found", status_code=404)
        if len(payload) > self._settings.max_upload_bytes:
            raise ImportError("File exceeds the upload size limit")
        if not payload:
            raise ImportError("File is empty")
        lowered = filename.lower()
        if (
            payload.startswith(b"%PDF")
            or lowered.endswith(".pdf")
            or content_type == "application/pdf"
        ):
            raise ImportError("PDF files are not supported in Phase 2")
        adapter = select_csv_adapter(
            filename=filename, content_type=content_type or "text/csv", payload=payload
        )
        if adapter is None:
            raise ImportError("File is not a supported CSV")
        try:
            inspection = adapter.inspect(payload, max_rows=self._settings.max_csv_rows)
        except CsvInspectError as error:
            raise ImportError(str(error)) from error

        file_hash = hashlib.sha256(payload).hexdigest()
        existing_batch = self._batches.get_for_user_account_file_hash(
            user.id, account_id, file_hash
        )
        if existing_batch is not None:
            result = self._batch_read(existing_batch, include_inspection=True)
            result.reused = True
            return result

        storage_key = f"{uuid.uuid4().hex}.csv"
        storage_path = self._storage_path(storage_key)
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        storage_path.write_bytes(payload)

        document = self._documents.add(
            Document(
                user_id=user.id,
                account_id=account.id,
                original_filename=filename[:255],
                mime_type=content_type or "text/csv",
                storage_key=storage_key,
                file_hash=file_hash,
                detected_format="csv",
                processing_status="stored",
                extraction_method="csv",
            )
        )
        batch = self._batches.add(
            ImportBatch(
                user_id=user.id,
                account_id=account.id,
                document_id=document.id,
                source_type="csv",
                adapter_name=adapter.name,
                adapter_version=adapter.version,
                status="uploaded",
                row_count=inspection.row_count,
                detected_encoding=inspection.encoding,
                detected_delimiter=inspection.delimiter,
            )
        )
        self._session.commit()
        self._session.refresh(batch)
        result = self._batch_read(batch, include_inspection=True)
        return result

    def upload_pdf(
        self,
        user: User,
        *,
        account_id: uuid.UUID,
        filename: str,
        content_type: str,
        payload: bytes,
    ) -> tuple[ImportBatchRead, list[ImportRowRead]]:
        account = self._accounts.get_for_user(user.id, account_id)
        if account is None:
            raise ImportError("Account not found", status_code=404)
        if len(payload) > self._settings.max_upload_bytes:
            raise ImportError("File exceeds the upload size limit")
        if not payload:
            raise ImportError("File is empty")
        lowered = filename.lower()
        if not (
            payload.startswith(b"%PDF")
            or lowered.endswith(".pdf")
            or content_type == "application/pdf"
        ):
            raise ImportError("File is not a supported PDF")
        try:
            pdf_kind = classify_pdf(payload, max_pages=self._settings.max_pdf_pages)
        except ValueError as error:
            raise ImportError(str(error)) from error
        if not pdf_kind.is_pdf:
            raise ImportError("File is not a supported PDF")

        file_hash = hashlib.sha256(payload).hexdigest()
        existing_batch = self._batches.get_for_user_account_file_hash(
            user.id, account_id, file_hash
        )
        if existing_batch is not None:
            preview = self.get_preview(user.id, existing_batch.id)
            if preview is not None:
                batch_read, rows = preview
                batch_read.reused = True
                return batch_read, rows

        storage_key = f"{uuid.uuid4().hex}.pdf"
        storage_path = self._storage_path(storage_key)
        storage_path.parent.mkdir(parents=True, exist_ok=True)
        storage_path.write_bytes(payload)

        document = self._documents.add(
            Document(
                user_id=user.id,
                account_id=account.id,
                original_filename=filename[:255],
                mime_type=content_type or "application/pdf",
                storage_key=storage_key,
                file_hash=file_hash,
                detected_institution=None,
                detected_format="pdf",
                processing_status="processing",
                extraction_method=None,
            )
        )
        batch = self._batches.add(
            ImportBatch(
                user_id=user.id,
                account_id=account.id,
                document_id=document.id,
                source_type="pdf",
                adapter_name=None,
                adapter_version=None,
                status="processing",
                row_count=0,
            )
        )
        self._session.commit()

        extraction = extract_pdf(payload, likely_scanned=pdf_kind.likely_scanned)
        try:
            extracted_text = joined_text(extraction.pages)
            if not extracted_text.strip():
                batch.status = "failed"
                batch.error_summary = "No extractable text was found in this PDF"
                document.processing_status = "failed"
                document.extraction_method = extraction.method
                batch.mapping_json = json.dumps(
                    {"kind": "pdf", "extracted_text": "", "reconciliation": None}
                )
                self._session.commit()
                preview = self.get_preview(user.id, batch.id)
                assert preview is not None
                return preview

            detection, parsed = parse_with_bnp_adapter(extraction, currency=account.currency)
            adapter = select_pdf_adapter(extraction)
            pdf_context = self._pdf_context_from_text(extracted_text, parsed)
            batch.mapping_json = json.dumps(
                {
                    "kind": "pdf",
                    "extracted_text": extracted_text,
                    "reconciliation": pdf_context.reconciliation.model_dump()
                    if pdf_context.reconciliation
                    else None,
                }
            )
            document.extraction_method = extraction.method
            document.detected_institution = "BNP Paribas" if detection.supported else None
            document.detected_format = detection.format_name
            self._persist_pdf_statement_balances(document, parsed)

            if adapter is None or parsed is None or not parsed.rows:
                batch.status = "needs_review"
                batch.error_summary = "PDF layout is not fully supported; review extracted text"
                document.processing_status = "needs_review"
                if adapter is not None:
                    batch.adapter_name = adapter.name
                    batch.adapter_version = adapter.version
                self._session.commit()
                preview = self.get_preview(user.id, batch.id)
                assert preview is not None
                return preview

            batch.adapter_name = adapter.name
            batch.adapter_version = adapter.version
            invalid_count = self._persist_normalized_rows(
                user, batch, account, parsed.rows, source_type="pdf"
            )
            batch.row_count = len(parsed.rows)
            batch.invalid_count = invalid_count
            if any(warn for warn in parsed.adapter_warnings):
                batch.error_summary = "; ".join(parsed.adapter_warnings)
            recon = parsed.reconciliation
            if recon is not None and recon.balances_reconcile is False:
                invalid_count = max(invalid_count, 0)
                batch.error_summary = (
                    (batch.error_summary + "; " if batch.error_summary else "")
                    + "Statement balances do not reconcile with parsed movements"
                )
            batch.status = "needs_review" if invalid_count else "needs_review"
            document.processing_status = "needs_review"
            self._session.commit()
            preview = self.get_preview(user.id, batch.id)
            assert preview is not None
            return preview
        finally:
            extraction.close()

    def apply_mapping(
        self, user: User, batch_id: uuid.UUID, mapping: CsvMapping
    ) -> tuple[ImportBatchRead, list[ImportRowRead]]:
        batch = self._require_batch(user.id, batch_id)
        if batch.status == "committed":
            raise ImportError("Committed imports cannot be remapped")
        account = self._accounts.get_for_user(user.id, batch.account_id)
        if account is None:
            raise ImportError("Account not found", status_code=404)
        document = self._require_document(user.id, batch)
        payload = self._read_payload(document)
        adapter = select_csv_adapter(
            filename=document.original_filename,
            content_type=document.mime_type,
            payload=payload,
        )
        if adapter is None:
            raise ImportError("File is not a supported CSV")
        encoding = batch.detected_encoding or "utf-8"
        delimiter = batch.detected_delimiter or ","
        headers, data_rows = adapter.parse(payload, encoding, delimiter)
        missing = [name for name in mapping.required_headers() if name not in headers]
        if missing:
            raise ImportError(f"Mapped columns are missing: {', '.join(missing)}")

        self._rows.delete_for_batch(user.id, batch.id)
        normalized_rows = adapter.normalize(headers, data_rows, mapping, account.currency)
        invalid_count = self._persist_normalized_rows(user, batch, account, normalized_rows)
        batch.mapping_json = mapping.model_dump_json()
        batch.invalid_count = invalid_count
        batch.status = "needs_review"
        batch.error_summary = None
        document.processing_status = "needs_review"
        self._session.commit()
        preview = self.get_preview(user.id, batch.id)
        assert preview is not None
        return preview

    def update_row(
        self, user: User, batch_id: uuid.UUID, row_id: uuid.UUID, update: ImportRowUpdate
    ) -> ImportRowRead:
        batch = self._require_batch(user.id, batch_id)
        if batch.status == "committed":
            raise ImportError("Committed imports cannot be edited")
        row = self._rows.get_for_user(user.id, row_id)
        if row is None or row.import_batch_id != batch.id:
            raise ImportError("Import row not found", status_code=404)
        account = self._accounts.get_for_user(user.id, batch.account_id)
        if account is None:
            raise ImportError("Account not found", status_code=404)

        if update.transaction_date is not None:
            row.transaction_date = update.transaction_date
        if update.booking_date is not None:
            row.booking_date = update.booking_date
        if update.description_original is not None:
            row.description_original = update.description_original
        if update.amount is not None:
            row.amount = as_money(update.amount)
        if update.currency is not None:
            row.currency = update.currency.upper()
        if update.clear_category:
            row.category_id = None
            row.categorization_source = "manual"
            row.categorization_confidence = MANUAL_CONFIDENCE
        elif update.category_id is not None:
            category = self._categories.get_for_user(user.id, update.category_id)
            if category is None:
                raise ImportError("Category not found", status_code=404)
            row.category_id = category.id
            row.categorization_source = "manual"
            row.categorization_confidence = MANUAL_CONFIDENCE
            if update.save_rule:
                pattern = row.merchant_normalized or row.description_original or ""
                self._categorization.save_rule(
                    user,
                    category_id=category.id,
                    pattern=pattern,
                    match_field="merchant" if row.merchant_normalized else "description",
                    match_type="contains",
                )
        if update.review_status is not None:
            if update.review_status not in {"pending", "accepted", "excluded"}:
                raise ImportError("Unsupported review status")
            row.review_status = update.review_status

        warnings: list[str] = []
        valid = (
            row.transaction_date is not None
            and bool(row.description_original)
            and row.amount is not None
            and row.currency == account.currency
        )
        if row.transaction_date is None:
            warnings.append("Transaction date is missing")
        if not row.description_original:
            warnings.append("Description is missing")
        if row.amount is None:
            warnings.append("Amount is missing")
        if row.currency != account.currency:
            warnings.append("Currency does not match the account")
        if not valid and row.review_status != "excluded":
            row.review_status = "invalid"
        elif valid and row.review_status == "invalid":
            row.review_status = "accepted"
        if valid and row.transaction_date is not None and row.amount is not None:
            row.deduplication_hash = fingerprint(
                account_id=account.id,
                transaction_date=row.transaction_date,
                booking_date=row.booking_date,
                amount=row.amount,
                currency=row.currency or account.currency,
                description_original=row.description_original or "",
            )
        row.warnings = json.dumps(warnings)
        self._refresh_invalid_count(user.id, batch)
        self._session.commit()
        self._session.refresh(row)
        return self._row_read(row)

    def commit(self, user: User, batch_id: uuid.UUID) -> tuple[ImportBatchRead, list[uuid.UUID]]:
        batch = self._require_batch(user.id, batch_id)
        if batch.status == "committed":
            existing_ids = [
                row.id
                for row in self._transactions.list_for_account(user.id, batch.account_id)
                if row.import_batch_id == batch.id
            ]
            return self._batch_read(batch), existing_ids
        if batch.status not in {"needs_review", "ready"}:
            raise ImportError("Import is not ready to commit")
        account = self._accounts.get_for_user(user.id, batch.account_id)
        if account is None:
            raise ImportError("Account not found", status_code=404)
        rows = self._rows.list_for_batch(user.id, batch.id)
        if not rows:
            raise ImportError("Import has no preview rows")

        unresolved_invalid = [
            row for row in rows if row.review_status == "invalid"
        ]
        unresolved_similar = [
            row
            for row in rows
            if row.duplicate_status == "similar" and row.review_status == "pending"
        ]
        if unresolved_invalid:
            raise ImportError("Invalid rows must be corrected or excluded before commit")
        if unresolved_similar:
            raise ImportError("Similar rows must be accepted or excluded before commit")

        imported_ids: list[uuid.UUID] = []
        skipped = 0
        for row in rows:
            if row.review_status in {"excluded", "skipped"} or row.duplicate_status == "exact":
                skipped += 1
                continue
            if row.review_status != "accepted":
                raise ImportError("Every included row must be accepted before commit")
            if (
                row.transaction_date is None
                or not row.description_original
                or row.amount is None
                or row.currency != account.currency
            ):
                raise ImportError("Accepted rows must be valid before commit")
            dedup_hash = row.deduplication_hash or fingerprint(
                account_id=account.id,
                transaction_date=row.transaction_date,
                booking_date=row.booking_date,
                amount=row.amount,
                currency=row.currency,
                description_original=row.description_original,
            )
            if row.source_reference and self._transactions.get_by_source_reference(
                user.id, account.id, row.source_reference
            ):
                skipped += 1
                continue
            if self._transactions.get_by_dedup_hash(user.id, account.id, dedup_hash):
                skipped += 1
                continue
            transaction_type = "income" if row.amount > Decimal("0") else "expense"
            transaction = self._transactions.add(
                Transaction(
                    user_id=user.id,
                    account_id=account.id,
                    import_batch_id=batch.id,
                    transaction_date=row.transaction_date,
                    booking_date=row.booking_date,
                    description_original=row.description_original,
                    amount=row.amount,
                    currency=row.currency,
                    transaction_type=transaction_type,
                    category_id=row.category_id,
                    merchant_normalized=row.merchant_normalized,
                    is_internal_transfer=False,
                    status="posted",
                    source_reference=row.source_reference
                    or (
                        f"pdf:{batch.id}:{row.source_row_number}"
                        if batch.source_type == "pdf"
                        else f"csv:{batch.id}:{row.source_row_number}"
                    ),
                    deduplication_hash=dedup_hash,
                    categorization_source=(
                        row.categorization_source
                        if row.categorization_source
                        else ("manual" if row.category_id else None)
                    ),
                    categorization_confidence=(
                        row.categorization_confidence
                        if row.categorization_confidence is not None
                        else (MANUAL_CONFIDENCE if row.category_id else None)
                    ),
                )
            )
            imported_ids.append(transaction.id)

        batch.status = "committed"
        batch.imported_count = len(imported_ids)
        batch.skipped_duplicate_count = skipped
        document = self._require_document(user.id, batch)
        document.processing_status = "committed"
        self._session.commit()
        self._session.refresh(batch)
        return self._batch_read(batch), imported_ids

    def _require_batch(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> ImportBatch:
        batch = self._batches.get_for_user(user_id, batch_id)
        if batch is None:
            raise ImportError("Import not found", status_code=404)
        return batch

    def _require_document(self, user_id: uuid.UUID, batch: ImportBatch) -> Document:
        if batch.document_id is None:
            raise ImportError("Import document is missing")
        document = self._documents.get_for_user(user_id, batch.document_id)
        if document is None:
            raise ImportError("Import document is missing", status_code=404)
        return document

    def _storage_path(self, storage_key: str) -> Path:
        return Path(self._settings.upload_dir) / storage_key

    def _read_payload(self, document: Document) -> bytes:
        path = self._storage_path(document.storage_key)
        if not path.is_file():
            raise ImportError("Stored import file is missing")
        return path.read_bytes()

    def _persist_normalized_rows(
        self,
        user: User,
        batch: ImportBatch,
        account,
        normalized_rows: list[NormalizedTransaction],
        *,
        source_type: str = "csv",
    ) -> int:
        existing = self._transactions.list_for_account(user.id, account.id)
        invalid_count = 0
        for normalized in normalized_rows:
            duplicate_status = "none"
            similar_id = None
            review_status = "accepted" if normalized.valid else "invalid"
            if normalized.valid and "ocr_derived" in normalized.warnings:
                review_status = "pending"
            dedup_hash = None
            warnings = list(normalized.warnings)
            if normalized.valid and normalized.transaction_date and normalized.amount is not None:
                if normalized.source_reference:
                    matched_ref = self._transactions.get_by_source_reference(
                        user.id, account.id, normalized.source_reference
                    )
                    if matched_ref is not None:
                        duplicate_status = "exact"
                        review_status = "skipped"
                        warnings.append("Exact duplicate of an existing bank reference")
                if duplicate_status == "none":
                    dedup_hash = fingerprint(
                        account_id=account.id,
                        transaction_date=normalized.transaction_date,
                        booking_date=normalized.booking_date,
                        amount=normalized.amount,
                        currency=normalized.currency or account.currency,
                        description_original=normalized.description_original or "",
                    )
                    if self._transactions.get_by_dedup_hash(user.id, account.id, dedup_hash):
                        duplicate_status = "exact"
                        review_status = "skipped"
                        warnings.append("Exact duplicate of an existing transaction")
                if duplicate_status == "none":
                    similar = find_similar_transaction(
                        normalized.transaction_date,
                        normalized.amount,
                        normalized.currency or account.currency,
                        normalized.description_original or "",
                        existing,
                    )
                    if similar is not None:
                        duplicate_status = "similar"
                        similar_id = similar.id
                        review_status = "pending"
                        warnings.append("Similar transaction needs review")
            if not normalized.valid:
                invalid_count += 1
            merchant = None
            category_id = None
            categorization_source = None
            categorization_confidence = None
            if normalized.description_original:
                suggestion = self._categorization.suggest(
                    user.id,
                    description_original=normalized.description_original,
                    amount=normalized.amount,
                    source_type=source_type,
                    extraction_quality=normalized.extraction_quality
                    or ("high" if source_type == "csv" else None),
                )
                (
                    category_id,
                    categorization_source,
                    categorization_confidence,
                    merchant,
                ) = self._categorization.apply_suggestion_fields(suggestion)
                if suggestion.warning:
                    warnings.append(suggestion.warning)
            self._rows.add(
                ImportRow(
                    user_id=user.id,
                    import_batch_id=batch.id,
                    source_row_number=normalized.source_row_number,
                    raw_cells=json.dumps(normalized.raw_cells),
                    transaction_date=normalized.transaction_date,
                    booking_date=normalized.booking_date,
                    description_original=normalized.description_original,
                    amount=normalized.amount,
                    currency=normalized.currency,
                    source_reference=normalized.source_reference,
                    category_id=category_id,
                    merchant_normalized=merchant,
                    categorization_source=categorization_source,
                    categorization_confidence=categorization_confidence,
                    warnings=json.dumps(warnings),
                    duplicate_status=duplicate_status,
                    similar_transaction_id=similar_id,
                    review_status=review_status,
                    deduplication_hash=dedup_hash,
                    source_page=normalized.source_page,
                    source_snippet=normalized.source_snippet,
                    extraction_quality=normalized.extraction_quality,
                )
            )
        if source_type == "csv":
            batch.row_count = len(normalized_rows)
        return invalid_count

    def _pdf_context_from_text(self, extracted_text: str, parsed) -> ImportPdfContextRead:
        reconciliation = None
        if parsed is not None and parsed.reconciliation is not None:
            recon = parsed.reconciliation
            opening_as_of = getattr(recon, "opening_as_of", None)
            closing_as_of = getattr(recon, "closing_as_of", None)
            reconciliation = ImportPdfReconciliationRead(
                opening_balance=(
                    str(recon.opening_balance) if recon.opening_balance is not None else None
                ),
                closing_balance=(
                    str(recon.closing_balance) if recon.closing_balance is not None else None
                ),
                movements_total=str(recon.movements_total),
                balances_reconcile=recon.balances_reconcile,
                warnings=list(recon.warnings),
                opening_as_of=opening_as_of.isoformat() if opening_as_of is not None else None,
                closing_as_of=closing_as_of.isoformat() if closing_as_of is not None else None,
            )
        return ImportPdfContextRead(extracted_text=extracted_text, reconciliation=reconciliation)

    def _persist_pdf_statement_balances(self, document: Document, parsed) -> None:
        """Store parser-found statement balances. Coverage uses SOLDE as-of dates only."""
        if parsed is None or parsed.reconciliation is None:
            return
        recon = parsed.reconciliation
        if recon.opening_balance is not None:
            document.recorded_opening_balance = as_money(recon.opening_balance)
        if recon.closing_balance is not None:
            document.recorded_closing_balance = as_money(recon.closing_balance)
        opening_as_of = getattr(recon, "opening_as_of", None)
        closing_as_of = getattr(recon, "closing_as_of", None)
        if opening_as_of is not None:
            document.recorded_opening_as_of = opening_as_of
        if closing_as_of is not None:
            document.recorded_closing_as_of = closing_as_of
        # Coverage is recorded only when both statement as-of dates were found.
        # Do not infer coverage from min/max transaction dates.
        if opening_as_of is not None and closing_as_of is not None:
            document.statement_period_start = opening_as_of
            document.statement_period_end = closing_as_of

    def _read_pdf_context(self, batch: ImportBatch) -> ImportPdfContextRead | None:
        if batch.source_type != "pdf" or not batch.mapping_json:
            return None
        try:
            payload = json.loads(batch.mapping_json)
        except json.JSONDecodeError:
            return None
        if not isinstance(payload, dict) or payload.get("kind") != "pdf":
            return None
        recon_payload = payload.get("reconciliation")
        reconciliation = None
        if isinstance(recon_payload, dict):
            reconciliation = ImportPdfReconciliationRead.model_validate(recon_payload)
        extracted = payload.get("extracted_text")
        if not isinstance(extracted, str):
            extracted = ""
        return ImportPdfContextRead(extracted_text=extracted, reconciliation=reconciliation)

    def _refresh_invalid_count(self, user_id: uuid.UUID, batch: ImportBatch) -> None:
        rows = self._rows.list_for_batch(user_id, batch.id)
        batch.invalid_count = sum(1 for row in rows if row.review_status == "invalid")

    def _batch_read(
        self, batch: ImportBatch, *, include_inspection: bool = False
    ) -> ImportBatchRead:
        document = None
        if batch.document_id is not None:
            document = self._documents.get_for_user(batch.user_id, batch.document_id)
        inspection = None
        if include_inspection and document is not None:
            try:
                payload = self._read_payload(document)
                adapter = select_csv_adapter(
                    filename=document.original_filename,
                    content_type=document.mime_type,
                    payload=payload,
                )
                if adapter is not None:
                    inspected = adapter.inspect(payload, max_rows=self._settings.max_csv_rows)
                    inspection = ImportInspectionRead(
                        encoding=inspected.encoding,
                        delimiter=inspected.delimiter,
                        headers=inspected.headers,
                        sample_rows=inspected.sample_rows,
                        row_count=inspected.row_count,
                    )
            except (ImportError, CsvInspectError):
                inspection = None
        pdf_context = self._read_pdf_context(batch) if batch.source_type == "pdf" else None
        return ImportBatchRead(
            id=batch.id,
            account_id=batch.account_id,
            document_id=batch.document_id,
            source_type=batch.source_type,
            adapter_name=batch.adapter_name,
            adapter_version=batch.adapter_version,
            status=batch.status,
            row_count=batch.row_count,
            imported_count=batch.imported_count,
            skipped_duplicate_count=batch.skipped_duplicate_count,
            invalid_count=batch.invalid_count,
            error_summary=batch.error_summary,
            detected_encoding=batch.detected_encoding,
            detected_delimiter=batch.detected_delimiter,
            original_filename=document.original_filename if document else None,
            inspection=inspection,
            pdf_context=pdf_context,
            created_at=batch.created_at,
            updated_at=batch.updated_at,
        )

    def _row_read(self, row: ImportRow) -> ImportRowRead:
        raw_cells = json.loads(row.raw_cells)
        if not isinstance(raw_cells, list):
            raw_cells = []
        return ImportRowRead(
            id=row.id,
            import_batch_id=row.import_batch_id,
            source_row_number=row.source_row_number,
            raw_cells=[str(cell) for cell in raw_cells],
            transaction_date=row.transaction_date,
            booking_date=row.booking_date,
            description_original=row.description_original,
            amount=row.amount,
            currency=row.currency,
            source_reference=row.source_reference,
            category_id=row.category_id,
            merchant_normalized=row.merchant_normalized,
            categorization_source=row.categorization_source,
            categorization_confidence=row.categorization_confidence,
            warnings=_json_list(row.warnings),
            duplicate_status=row.duplicate_status,
            similar_transaction_id=row.similar_transaction_id,
            review_status=row.review_status,
            source_page=row.source_page,
            source_snippet=row.source_snippet,
            extraction_quality=row.extraction_quality,
        )
