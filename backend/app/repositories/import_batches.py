import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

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

    def add(self, batch: ImportBatch) -> ImportBatch:
        self._session.add(batch)
        self._session.flush()
        return batch
