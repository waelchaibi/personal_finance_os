from app.models.user import User


def test_consolidated_and_per_account_transactions(client, seeded_user: User) -> None:
    accounts = client.get("/accounts").json()
    by_name = {account["account_name"]: account["id"] for account in accounts}

    consolidated = client.get("/transactions")
    assert consolidated.status_code == 200
    all_rows = consolidated.json()
    account_ids = {row["account_id"] for row in all_rows}
    assert by_name["Everyday Current"] in account_ids
    assert by_name["Savings Pocket"] in account_ids

    current = client.get(
        "/transactions", params={"account_id": by_name["Everyday Current"]}
    )
    savings = client.get(f"/accounts/{by_name['Savings Pocket']}/transactions")
    assert current.status_code == 200
    assert savings.status_code == 200
    current_rows = current.json()
    savings_rows = savings.json()
    assert current_rows
    assert savings_rows
    assert {row["account_id"] for row in current_rows} == {by_name["Everyday Current"]}
    assert {row["account_id"] for row in savings_rows} == {by_name["Savings Pocket"]}
    assert len(current_rows) + len(savings_rows) == len(all_rows)
    current_ids = {row["id"] for row in current_rows}
    savings_ids = {row["id"] for row in savings_rows}
    assert current_ids.isdisjoint(savings_ids)
    assert current_ids | savings_ids == {row["id"] for row in all_rows}
