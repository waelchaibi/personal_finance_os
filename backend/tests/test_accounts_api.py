from app.models.user import User


def test_lists_two_seeded_accounts(client, seeded_user: User) -> None:
    response = client.get("/accounts")
    assert response.status_code == 200
    accounts = response.json()
    names = {account["account_name"] for account in accounts}
    assert names == {"Everyday Current", "Savings Pocket"}
    assert len(accounts) == 2
    for account in accounts:
        detail = client.get(f"/accounts/{account['id']}")
        assert detail.status_code == 200
        assert detail.json()["id"] == account["id"]
        assert detail.json()["currency"] == "EUR"
        assert isinstance(detail.json()["opening_balance"], str)
