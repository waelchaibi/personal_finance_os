from datetime import date
from decimal import Decimal

from app.core.money import as_money, money_to_string
from app.models.account import Account
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.transactions import TransactionRepository
from app.repositories.users import UserRepository
from sqlalchemy import text
from sqlalchemy.orm import Session


def test_as_money_rejects_float() -> None:
    try:
        as_money(10.10)  # type: ignore[arg-type]
    except TypeError as exc:
        assert "float" in str(exc)
    else:
        raise AssertionError("float money must be rejected")


def test_money_columns_are_numeric_14_2(db_session: Session) -> None:
    rows = db_session.execute(
        text(
            """
            SELECT table_name, column_name, data_type, numeric_precision, numeric_scale
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND (
                (table_name = 'transactions' AND column_name = 'amount')
                OR (table_name = 'accounts' AND column_name = 'opening_balance')
              )
            ORDER BY table_name, column_name
            """
        )
    ).all()
    assert rows == [
        ("accounts", "opening_balance", "numeric", 14, 2),
        ("transactions", "amount", "numeric", 14, 2),
    ]


def test_decimal_amount_round_trip(db_session: Session) -> None:
    users = UserRepository(db_session)
    accounts = AccountRepository(db_session)
    transactions = TransactionRepository(db_session)
    user = users.add(User(email="money@localhost.example", display_name="Money User"))
    account = accounts.add(
        Account(
            user_id=user.id,
            institution_name="Synthetic Bank",
            account_name="Money Check",
            account_type="checking",
            currency="EUR",
            opening_balance=as_money("10.10"),
            is_active=True,
        )
    )
    stored = transactions.add(
        Transaction(
            user_id=user.id,
            account_id=account.id,
            transaction_date=date(2026, 12, 20),
            description_original="SYNTHETIC DECIMAL CHECK",
            amount=as_money("10.10"),
            currency="EUR",
            transaction_type="income",
            is_internal_transfer=False,
            status="posted",
        )
    )
    db_session.commit()
    db_session.refresh(stored)
    db_session.refresh(account)

    assert isinstance(stored.amount, Decimal)
    assert stored.amount == Decimal("10.10")
    assert money_to_string(stored.amount) == "10.10"
    assert isinstance(account.opening_balance, Decimal)
    assert account.opening_balance == Decimal("10.10")

    db_session.expire_all()
    reloaded = transactions.get_for_user(user.id, stored.id)
    assert reloaded is not None
    assert reloaded.amount == Decimal("10.10")
    raw = db_session.execute(
        text("SELECT amount::text FROM transactions WHERE id = :id"),
        {"id": stored.id},
    ).scalar_one()
    assert raw == "10.10"


def test_api_returns_decimal_strings(client, seeded_user: User) -> None:
    response = client.get("/transactions")
    assert response.status_code == 200
    payload = response.json()
    interest = next(
        row for row in payload if row["description_original"] == "SYNTHETIC SAVINGS INTEREST"
    )
    assert interest["amount"] == "10.10"
    assert isinstance(interest["amount"], str)
    assert '"amount":"10.10"' in response.text or '"amount": "10.10"' in response.text

    accounts = client.get("/accounts")
    assert accounts.status_code == 200
    opening = accounts.json()[0]["opening_balance"]
    assert isinstance(opening, str)
    as_money(opening)
