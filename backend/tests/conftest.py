import os
from collections.abc import Generator
from datetime import date
from decimal import Decimal

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://finance:change-me@localhost:5432/personal_finance_os"
)
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")
os.environ.setdefault("LOCAL_USER_EMAIL", "owner@localhost.example")
os.environ.setdefault("UPLOAD_DIR", "/tmp/personal_finance_os_test_uploads")

from app.core.config import get_settings
from app.core.money import as_money
from app.db.seed import seed_local_ledger
from app.db.session import get_engine, get_session_factory
from app.main import app
from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from app.repositories.users import UserRepository

LEDGER_TABLES = (
    "description_repair_audits",
    "transactions",
    "categorization_rules",
    "import_rows",
    "import_batches",
    "documents",
    "categories",
    "accounts",
    "users",
)


def _alembic_config() -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", get_settings().database_url)
    return config


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    get_settings.cache_clear()
    command.upgrade(_alembic_config(), "head")


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def clean_ledger(migrated_database: None) -> Generator[None, None, None]:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(LEDGER_TABLES)} CASCADE"))
    yield
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(LEDGER_TABLES)} CASCADE"))


@pytest.fixture
def seeded_user(db_session: Session) -> User:
    return seed_local_ledger(db_session)


@pytest.fixture
def client(seeded_user: User) -> TestClient:
    return TestClient(app)


@pytest.fixture
def other_user_account(db_session: Session) -> Account:
    users = UserRepository(db_session)
    accounts = AccountRepository(db_session)
    categories = CategoryRepository(db_session)
    transactions = TransactionRepository(db_session)
    other = users.add(
        User(email="other@localhost.example", display_name="Other User")
    )
    category = categories.add(Category(user_id=other.id, name="Other Category"))
    account = accounts.add(
        Account(
            user_id=other.id,
            institution_name="Synthetic Bank",
            account_name="Other Current",
            account_type="checking",
            currency="EUR",
            opening_balance=as_money("50.00"),
            is_active=True,
        )
    )
    transactions.add(
        Transaction(
            user_id=other.id,
            account_id=account.id,
            transaction_date=date(2026, 12, 2),
            description_original="OTHER USER ROW",
            amount=Decimal("12.34"),
            currency="EUR",
            transaction_type="income",
            category_id=category.id,
            is_internal_transfer=False,
            status="posted",
        )
    )
    db_session.commit()
    db_session.refresh(account)
    return account
