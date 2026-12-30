import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[Document]:
        statement = (
            select(Document)
            .where(Document.user_id == user_id)
            .order_by(Document.created_at.desc(), Document.id.asc())
        )
        return list(self._session.scalars(statement))

    def get_for_user(self, user_id: uuid.UUID, document_id: uuid.UUID) -> Document | None:
        statement = select(Document).where(Document.user_id == user_id, Document.id == document_id)
        return self._session.scalar(statement)

    def get_for_user_account_hash(
        self, user_id: uuid.UUID, account_id: uuid.UUID, file_hash: str
    ) -> Document | None:
        statement = select(Document).where(
            Document.user_id == user_id,
            Document.account_id == account_id,
            Document.file_hash == file_hash,
        )
        return self._session.scalar(statement)

    def add(self, document: Document) -> Document:
        self._session.add(document)
        self._session.flush()
        return document
