import uuid

from sqlalchemy.orm import Session

from app.models.account import Account
from app.repositories.accounts import AccountRepository


class AccountService:
    def __init__(self, session: Session) -> None:
        self._accounts = AccountRepository(session)

    def list_accounts(self, user_id: uuid.UUID) -> list[Account]:
        return self._accounts.list_for_user(user_id)

    def get_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account | None:
        return self._accounts.get_for_user(user_id, account_id)
