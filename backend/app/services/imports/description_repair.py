from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ingestion.banks.bnp_paribas.adapter import parse_with_bnp_adapter
from app.ingestion.dedup import fingerprint
from app.ingestion.pdf.detect import classify_pdf
from app.ingestion.pdf.extract import extract_pdf, joined_text
from app.models.description_repair_audit import DescriptionRepairAudit
from app.models.import_batch import ImportBatch
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.documents import DocumentRepository
from app.repositories.import_batches import ImportBatchRepository
from app.repositories.import_rows import ImportRowRepository
from app.repositories.transactions import TransactionRepository


class DescriptionRepairError(ValueError):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class DescriptionRepairService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._accounts = AccountRepository(session)
        self._documents = DocumentRepository(session)
        self._batches = ImportBatchRepository(session)
        self._rows = ImportRowRepository(session)
        self._transactions = TransactionRepository(session)
        self._settings = get_settings()

    def preview(self, user_id: uuid.UUID) -> dict[str, object]:
        return self._repair(user_id, apply=False)

    def apply(self, user: User, *, confirm: bool) -> dict[str, object]:
        if not confirm:
            raise DescriptionRepairError(
                "Description repair requires confirm=true after preview"
            )
        result = self._repair(user.id, apply=True)
        self._session.commit()
        return result

    def list_audits(self, user_id: uuid.UUID) -> list[DescriptionRepairAudit]:
        from sqlalchemy import select

        statement = (
            select(DescriptionRepairAudit)
            .where(DescriptionRepairAudit.user_id == user_id)
            .order_by(
                DescriptionRepairAudit.created_at.desc(),
                DescriptionRepairAudit.id.asc(),
            )
        )
        return list(self._session.scalars(statement))

    def _repair(self, user_id: uuid.UUID, *, apply: bool) -> dict[str, object]:
        candidates: list[dict[str, object]] = []
        changed = 0
        unchanged = 0
        unmatched = 0
        for batch in self._committed_pdf_batches(user_id):
            batch_changed, batch_unchanged, batch_unmatched, batch_candidates = (
                self._repair_batch(user_id, batch, apply=apply)
            )
            changed += batch_changed
            unchanged += batch_unchanged
            unmatched += batch_unmatched
            candidates.extend(batch_candidates)
        return {
            "candidate_count": len(candidates),
            "changed_count": changed,
            "unchanged_count": unchanged,
            "unmatched_count": unmatched,
            "applied": apply,
            "candidates": candidates,
        }

    def _committed_pdf_batches(self, user_id: uuid.UUID) -> list[ImportBatch]:
        return [
            batch
            for batch in self._batches.list_for_user(user_id)
            if batch.source_type == "pdf" and batch.status == "committed"
        ]

    def _repair_batch(
        self, user_id: uuid.UUID, batch: ImportBatch, *, apply: bool
    ) -> tuple[int, int, int, list[dict[str, object]]]:
        account = self._accounts.get_for_user(user_id, batch.account_id)
        if account is None or batch.document_id is None:
            return 0, 0, 1, []
        document = self._documents.get_for_user(user_id, batch.document_id)
        if document is None:
            return 0, 0, 1, []
        parsed_rows = self._reparse_document(document.storage_key, account.currency)
        import_rows = {
            row.source_row_number: row for row in self._rows.list_for_batch(user_id, batch.id)
        }
        batch_transactions = [
            row
            for row in self._transactions.list_for_account(user_id, account.id)
            if row.import_batch_id == batch.id
        ]
        used_ids: set[uuid.UUID] = set()
        changed = 0
        unchanged = 0
        unmatched = 0
        candidates: list[dict[str, object]] = []
        pending: list[tuple[Transaction, object, str]] = []
        for parsed in parsed_rows:
            if (
                parsed.transaction_date is None
                or parsed.amount is None
                or not parsed.description_original
            ):
                unmatched += 1
                continue
            transaction = self._match_transaction(
                user_id,
                account.id,
                batch.id,
                parsed.source_row_number,
                parsed.transaction_date,
                parsed.booking_date,
                parsed.amount,
                batch_transactions,
                used_ids,
            )
            if transaction is None:
                unmatched += 1
                continue
            used_ids.add(transaction.id)
            repaired = parsed.description_original[:500]
            if (
                transaction.amount != parsed.amount
                or transaction.transaction_date != parsed.transaction_date
                or transaction.account_id != account.id
            ):
                unmatched += 1
                continue
            item = {
                "transaction_id": str(transaction.id),
                "import_batch_id": str(batch.id),
                "source_row_number": parsed.source_row_number,
                "transaction_date": transaction.transaction_date.isoformat(),
                "amount": transaction.amount,
                "current_description": transaction.description_original,
                "repaired_description": repaired,
            }
            candidates.append(item)
            if transaction.description_original == repaired:
                unchanged += 1
                continue
            changed += 1
            pending.append(
                (transaction, import_rows.get(parsed.source_row_number), repaired)
            )
        unmatched += sum(1 for row in batch_transactions if row.id not in used_ids)
        if apply and pending:
            self._assert_no_fingerprint_collisions(user_id, pending)
            for transaction, import_row, repaired in pending:
                self._apply_row(user_id, batch, transaction, import_row, repaired)
        return changed, unchanged, unmatched, candidates

    def _match_transaction(
        self,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        batch_id: uuid.UUID,
        source_row_number: int,
        transaction_date,
        booking_date,
        amount,
        batch_transactions: list[Transaction],
        used_ids: set[uuid.UUID],
    ) -> Transaction | None:
        source_reference = f"pdf:{batch_id}:{source_row_number}"
        matched = self._transactions.get_by_source_reference(
            user_id, account_id, source_reference
        )
        if matched is not None and matched.id not in used_ids:
            return matched
        for transaction in batch_transactions:
            if transaction.id in used_ids:
                continue
            if (
                transaction.transaction_date == transaction_date
                and transaction.booking_date == booking_date
                and transaction.amount == amount
            ):
                return transaction
        return None

    def _assert_no_fingerprint_collisions(
        self,
        user_id: uuid.UUID,
        pending: list[tuple[Transaction, object, str]],
    ) -> None:
        planned_ids = {transaction.id for transaction, _import_row, _repaired in pending}
        planned_hashes: dict[str, uuid.UUID] = {}
        for transaction, _import_row, repaired in pending:
            new_hash = fingerprint(
                account_id=transaction.account_id,
                transaction_date=transaction.transaction_date,
                booking_date=transaction.booking_date,
                amount=transaction.amount,
                currency=transaction.currency,
                description_original=repaired,
            )
            owner = planned_hashes.get(new_hash)
            if owner is not None and owner != transaction.id:
                raise DescriptionRepairError(
                    "Repaired description would collide with another transaction fingerprint"
                )
            planned_hashes[new_hash] = transaction.id
            collision = self._transactions.get_by_dedup_hash(
                user_id, transaction.account_id, new_hash
            )
            if (
                collision is not None
                and collision.id != transaction.id
                and collision.id not in planned_ids
            ):
                raise DescriptionRepairError(
                    "Repaired description would collide with another transaction fingerprint"
                )

    def _apply_row(
        self,
        user_id: uuid.UUID,
        batch: ImportBatch,
        transaction: Transaction,
        import_row,
        repaired: str,
    ) -> None:
        previous_description = transaction.description_original
        previous_hash = transaction.deduplication_hash
        new_hash = fingerprint(
            account_id=transaction.account_id,
            transaction_date=transaction.transaction_date,
            booking_date=transaction.booking_date,
            amount=transaction.amount,
            currency=transaction.currency,
            description_original=repaired,
        )
        transaction.description_original = repaired
        transaction.deduplication_hash = new_hash
        transaction.merchant_normalized = None
        if import_row is not None:
            import_row.description_original = repaired
            import_row.deduplication_hash = new_hash
            import_row.merchant_normalized = None
        self._session.add(
            DescriptionRepairAudit(
                user_id=user_id,
                transaction_id=transaction.id,
                import_batch_id=batch.id,
                previous_description=previous_description,
                repaired_description=repaired,
                previous_deduplication_hash=previous_hash,
                repaired_deduplication_hash=new_hash,
            )
        )

    def _reparse_document(self, storage_key: str, currency: str):
        path = Path(self._settings.upload_dir) / storage_key
        if not path.is_file():
            raise DescriptionRepairError("Stored import file is missing", status_code=404)
        payload = path.read_bytes()
        pdf_kind = classify_pdf(payload, max_pages=self._settings.max_pdf_pages)
        extraction = extract_pdf(payload, likely_scanned=pdf_kind.likely_scanned)
        try:
            extracted_text = joined_text(extraction.pages)
            if not extracted_text.strip():
                raise DescriptionRepairError("Stored PDF has no extractable text")
            _detection, parsed = parse_with_bnp_adapter(
                extraction, currency=currency
            )
            if parsed is None:
                raise DescriptionRepairError("Stored PDF is not a supported BNP layout")
            return parsed.rows
        finally:
            extraction.close()
