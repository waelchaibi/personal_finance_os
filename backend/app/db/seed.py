"""Load synthetic ledger fixtures for the configured local user.

This is local and test setup only. It does not read bank statements.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.money import as_money
from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.repositories.users import UserRepository
from app.services.categorization.catalog import STARTER_CATEGORIES

SEED_NAMESPACE = uuid.UUID("6f3d2c1a-9b8e-4d7c-a5f4-3210fedcba98")

CATEGORIES = STARTER_CATEGORIES

ACCOUNTS = (
    {
        "key": "current",
        "institution_name": "Synthetic Bank",
        "account_name": "Everyday Current",
        "account_type": "checking",
        "currency": "EUR",
        "masked_external_reference": "****1001",
        "opening_balance": "1250.00",
    },
    {
        "key": "savings",
        "institution_name": "Synthetic Bank",
        "account_name": "Savings Pocket",
        "account_type": "savings",
        "currency": "EUR",
        "masked_external_reference": "****1002",
        "opening_balance": "4000.00",
    },
)

TRANSACTIONS = (
    {
        "key": "salary-dec",
        "account": "current",
        "transaction_date": date(2026, 12, 1),
        "booking_date": date(2026, 12, 1),
        "description_original": "SYNTHETIC SALARY DECEMBER",
        "amount": "2400.00",
        "transaction_type": "income",
        "category": "Salary",
        "is_internal_transfer": False,
    },
    {
        "key": "market-dec",
        "account": "current",
        "transaction_date": date(2026, 12, 3),
        "booking_date": date(2026, 12, 4),
        "description_original": "SYNTHETIC MARKET GROCERIES",
        "amount": "-42.50",
        "transaction_type": "expense",
        "category": "Groceries",
        "is_internal_transfer": False,
    },
    {
        "key": "rent-dec",
        "account": "current",
        "transaction_date": date(2026, 12, 5),
        "booking_date": date(2026, 12, 5),
        "description_original": "SYNTHETIC RENT DECEMBER",
        "amount": "-780.00",
        "transaction_type": "expense",
        "category": "Housing",
        "is_internal_transfer": False,
    },
    {
        "key": "transfer-out",
        "account": "current",
        "transaction_date": date(2026, 12, 10),
        "booking_date": date(2026, 12, 10),
        "description_original": "SYNTHETIC TRANSFER TO SAVINGS",
        "amount": "-200.00",
        "transaction_type": "transfer",
        "category": "Transfer",
        "is_internal_transfer": True,
        "transfer_key": "dec-save",
    },
    {
        "key": "transfer-in",
        "account": "savings",
        "transaction_date": date(2026, 12, 10),
        "booking_date": date(2026, 12, 10),
        "description_original": "SYNTHETIC TRANSFER FROM CURRENT",
        "amount": "200.00",
        "transaction_type": "transfer",
        "category": "Transfer",
        "is_internal_transfer": True,
        "transfer_key": "dec-save",
    },
    {
        "key": "interest-dec",
        "account": "savings",
        "transaction_date": date(2026, 12, 15),
        "booking_date": date(2026, 12, 15),
        "description_original": "SYNTHETIC SAVINGS INTEREST",
        "amount": "10.10",
        "transaction_type": "income",
        "category": "Interest",
        "is_internal_transfer": False,
    },
)


def seed_id(kind: str, key: str) -> uuid.UUID:
    return uuid.uuid5(SEED_NAMESPACE, f"{kind}:{key}")


def _dedup_hash(account_key: str, row: dict[str, object]) -> str:
    payload = "|".join(
        [
            account_key,
            str(row["transaction_date"]),
            str(row["amount"]),
            str(row["description_original"]),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def seed_local_ledger(session: Session) -> User:
    settings = get_settings()
    users = UserRepository(session)
    accounts = AccountRepository(session)
    categories = CategoryRepository(session)
    transactions = TransactionRepository(session)

    user = users.get_by_email(settings.local_user_email)
    if user is None:
        user = users.add(
            User(
                id=seed_id("user", settings.local_user_email),
                email=settings.local_user_email,
                display_name="Local Owner",
            )
        )

    category_by_name: dict[str, Category] = {}
    for name in CATEGORIES:
        existing = session.scalar(
            select(Category).where(Category.user_id == user.id, Category.name == name)
        )
        if existing is None:
            existing = categories.add(
                Category(id=seed_id("category", f"{user.id}:{name}"), user_id=user.id, name=name)
            )
        category_by_name[name] = existing

    account_by_key: dict[str, Account] = {}
    for spec in ACCOUNTS:
        account_id = seed_id("account", f"{user.id}:{spec['key']}")
        existing_account = accounts.get_for_user(user.id, account_id)
        if existing_account is None:
            existing_account = accounts.add(
                Account(
                    id=account_id,
                    user_id=user.id,
                    institution_name=spec["institution_name"],
                    account_name=spec["account_name"],
                    account_type=spec["account_type"],
                    currency=spec["currency"],
                    masked_external_reference=spec["masked_external_reference"],
                    opening_balance=as_money(spec["opening_balance"]),
                    is_active=True,
                )
            )
        account_by_key[spec["key"]] = existing_account

    for spec in TRANSACTIONS:
        transaction_id = seed_id("transaction", f"{user.id}:{spec['key']}")
        if transactions.get_for_user(user.id, transaction_id) is not None:
            continue
        transfer_group_id = None
        if spec.get("transfer_key"):
            transfer_group_id = seed_id("transfer", f"{user.id}:{spec['transfer_key']}")
        category = category_by_name[str(spec["category"])]
        account = account_by_key[str(spec["account"])]
        amount = as_money(str(spec["amount"]))
        transactions.add(
            Transaction(
                id=transaction_id,
                user_id=user.id,
                account_id=account.id,
                import_batch_id=None,
                transaction_date=spec["transaction_date"],
                booking_date=spec["booking_date"],
                description_original=str(spec["description_original"]),
                merchant_normalized=None,
                amount=amount,
                currency=account.currency,
                transaction_type=str(spec["transaction_type"]),
                category_id=category.id,
                is_internal_transfer=bool(spec["is_internal_transfer"]),
                transfer_group_id=transfer_group_id,
                status="posted",
                source_reference=f"seed:{spec['key']}",
                deduplication_hash=_dedup_hash(str(spec["account"]), spec),
                categorization_source="seed",
                categorization_confidence=Decimal("1.0000"),
            )
        )

    session.commit()
    session.refresh(user)
    return user


def main() -> None:
    from app.db.session import get_session_factory

    session = get_session_factory()()
    try:
        user = seed_local_ledger(session)
        print(f"Seeded local ledger for {user.email}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
