import uuid

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.import_batch import ImportBatch


class ImportBatchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[ImportBatch]:
        statement = (
            select(ImportBatch)
            .where(ImportBatch.user_id == user_id)
            .order_by(ImportBatch.created_at.desc(), ImportBatch.id.asc())
        )
        return list(self._session.scalars(statement))

    def get_for_user(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> ImportBatch | None:
        statement = select(ImportBatch).where(
            ImportBatch.user_id == user_id, ImportBatch.id == batch_id
        )
        return self._session.scalar(statement)

    def get_for_user_document(
        self, user_id: uuid.UUID, document_id: uuid.UUID
    ) -> ImportBatch | None:
        statement = (
            select(ImportBatch)
            .where(ImportBatch.user_id == user_id, ImportBatch.document_id == document_id)
            .order_by(ImportBatch.created_at.desc(), ImportBatch.id.asc())
        )
        return self._session.scalars(statement).first()

    def get_for_user_account_file_hash(
        self, user_id: uuid.UUID, account_id: uuid.UUID, file_hash: str
    ) -> ImportBatch | None:
        """Batch to reuse for this file: committed if any, else the newest preview batch."""
        committed_first = case((ImportBatch.status == "committed", 0), else_=1)
        statement = (
            select(ImportBatch)
            .join(
                Document,
                (ImportBatch.document_id == Document.id)
                & (ImportBatch.user_id == Document.user_id),
            )
            .where(
                Document.user_id == user_id,
                Document.account_id == account_id,
                Document.file_hash == file_hash,
            )
            .order_by(
                committed_first,
                ImportBatch.created_at.desc(),
                ImportBatch.id.asc(),
            )
        )
        return self._session.scalars(statement).first()

    def add(self, batch: ImportBatch) -> ImportBatch:
        self._session.add(batch)
        self._session.flush()
        return batch
