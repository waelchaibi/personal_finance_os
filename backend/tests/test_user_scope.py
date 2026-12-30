from uuid import UUID

from app.models.account import Account
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.categories import CategoryRepository
from app.repositories.transactions import TransactionRepository
from sqlalchemy.orm import Session


def test_repositories_hide_other_users_rows(
    db_session: Session, seeded_user: User, other_user_account: Account
) -> None:
    accounts = AccountRepository(db_session)
    transactions = TransactionRepository(db_session)
    categories = CategoryRepository(db_session)

    own_accounts = accounts.list_for_user(seeded_user.id)
    assert {account.account_name for account in own_accounts} == {
        "Everyday Current",
        "Savings Pocket",
    }
    assert accounts.get_for_user(seeded_user.id, other_user_account.id) is None
    assert transactions.list_for_user(seeded_user.id, account_id=other_user_account.id) == []
    other_categories = categories.list_for_user(other_user_account.user_id)
    own_categories = categories.list_for_user(seeded_user.id)
    assert {category.name for category in other_categories} == {"Other Category"}
    assert "Other Category" not in {category.name for category in own_categories}


def test_http_hides_other_users_account(
    client, seeded_user: User, other_user_account: Account
) -> None:
    listed = client.get("/accounts")
    assert listed.status_code == 200
    listed_ids = {account["id"] for account in listed.json()}
    assert str(other_user_account.id) not in listed_ids

    missing = client.get(f"/accounts/{other_user_account.id}")
    assert missing.status_code == 404

    foreign_query = client.get(
        "/transactions", params={"account_id": str(other_user_account.id)}
    )
    assert foreign_query.status_code == 404

    nested = client.get(f"/accounts/{other_user_account.id}/transactions")
    assert nested.status_code == 404

    categories = client.get("/categories")
    assert categories.status_code == 200
    assert "Other Category" not in {row["name"] for row in categories.json()}

    unknown = client.get(f"/accounts/{UUID(int=0)}")
    assert unknown.status_code == 404
