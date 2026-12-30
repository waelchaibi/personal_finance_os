import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account


class AccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[Account]:
        statement = (
            select(Account)
            .where(Account.user_id == user_id)
            .order_by(Account.account_name.asc(), Account.id.asc())
        )
        return list(self._session.scalars(statement))

    def get_for_user(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account | None:
        statement = select(Account).where(Account.user_id == user_id, Account.id == account_id)
        return self._session.scalar(statement)

    def add(self, account: Account) -> Account:
        self._session.add(account)
        self._session.flush()
        return account
