import uuid

from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository


class LedgerService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._accounts = AccountRepository(session)
        self._categories = CategoryRepository(session)
        self._transactions = TransactionRepository(session)

    def list_categories(self, user_id: uuid.UUID) -> list[Category]:
        from app.services.categorization.service import CategorizationService

        CategorizationService(self._session).ensure_starter_categories(user_id)
        self._session.commit()
        return self._categories.list_for_user(user_id)

    def get_owned_account(self, user_id: uuid.UUID, account_id: uuid.UUID) -> Account | None:
        return self._accounts.get_for_user(user_id, account_id)

    def list_transactions(
        self,
        user_id: uuid.UUID,
        *,
        account_id: uuid.UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Transaction] | None:
        if account_id is not None and self._accounts.get_for_user(user_id, account_id) is None:
            return None
        return self._transactions.list_for_user(
            user_id, account_id=account_id, limit=limit, offset=offset
        )
