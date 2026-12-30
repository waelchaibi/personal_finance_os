import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction


class TransactionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(
        self,
        user_id: uuid.UUID,
        *,
        account_id: uuid.UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Transaction]:
        statement = select(Transaction).where(Transaction.user_id == user_id)
        if account_id is not None:
            statement = statement.where(Transaction.account_id == account_id)
        statement = (
            statement.order_by(Transaction.transaction_date.desc(), Transaction.id.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._session.scalars(statement))

    def get_for_user(self, user_id: uuid.UUID, transaction_id: uuid.UUID) -> Transaction | None:
        statement = select(Transaction).where(
            Transaction.user_id == user_id, Transaction.id == transaction_id
        )
        return self._session.scalar(statement)

    def add(self, transaction: Transaction) -> Transaction:
        self._session.add(transaction)
        self._session.flush()
        return transaction
