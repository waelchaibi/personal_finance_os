import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.category import Category
from app.models.document import Document
from app.models.import_batch import ImportBatch
from app.models.transaction import Transaction


class AnalyticsRepository:
    """User-scoped reads for analytics. Calculation rules stay in the service."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_accounts(self, user_id: uuid.UUID) -> list[Account]:
        statement = (
            select(Account)
            .where(Account.user_id == user_id)
            .order_by(Account.account_name.asc(), Account.id.asc())
        )
        return list(self._session.scalars(statement))

    def get_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account | None:
        statement = select(Account).where(Account.user_id == user_id, Account.id == account_id)
        return self._session.scalar(statement)

    def list_categories(self, user_id: uuid.UUID) -> list[Category]:
        statement = select(Category).where(Category.user_id == user_id)
        return list(self._session.scalars(statement))

    def list_transactions(
        self,
        user_id: uuid.UUID,
        *,
        account_ids: list[uuid.UUID],
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[Transaction]:
        if not account_ids:
            return []
        statement = select(Transaction).where(
            Transaction.user_id == user_id,
            Transaction.account_id.in_(account_ids),
        )
        if date_from is not None:
            statement = statement.where(Transaction.transaction_date >= date_from)
        if date_to is not None:
            statement = statement.where(Transaction.transaction_date <= date_to)
        statement = statement.order_by(
            Transaction.transaction_date.asc(), Transaction.id.asc()
        )
        return list(self._session.scalars(statement))

    def list_committed_documents(
        self, user_id: uuid.UUID, account_ids: list[uuid.UUID]
    ) -> list[Document]:
        if not account_ids:
            return []
        statement = (
            select(Document)
            .join(
                ImportBatch,
                (ImportBatch.document_id == Document.id)
                & (ImportBatch.user_id == Document.user_id),
            )
            .where(
                Document.user_id == user_id,
                Document.account_id.in_(account_ids),
                ImportBatch.status == "committed",
            )
            .order_by(Document.created_at.desc(), Document.id.asc())
        )
        return list(self._session.scalars(statement))

    def latest_committed_import(
        self, user_id: uuid.UUID, account_ids: list[uuid.UUID]
    ) -> ImportBatch | None:
        if not account_ids:
            return None
        statement = (
            select(ImportBatch)
            .where(
                ImportBatch.user_id == user_id,
                ImportBatch.account_id.in_(account_ids),
                ImportBatch.status == "committed",
            )
            .order_by(ImportBatch.updated_at.desc(), ImportBatch.id.asc())
        )
        return self._session.scalars(statement).first()
