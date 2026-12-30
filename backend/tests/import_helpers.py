from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "csv"

SIGNED_MAPPING = {
    "transaction_date": "Date",
    "description": "Description",
    "amount": "Amount",
    "currency": "Currency",
    "date_format": "YYYY-MM-DD",
    "decimal_separator": ".",
}

DEBIT_CREDIT_MAPPING = {
    "transaction_date": "Date",
    "description": "Description",
    "debit": "Debit",
    "credit": "Credit",
    "currency": "Currency",
    "date_format": "DD/MM/YYYY",
    "decimal_separator": ",",
}


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def current_account_id(client) -> str:
    accounts = client.get("/accounts").json()
    return next(
        account["id"] for account in accounts if account["account_name"] == "Everyday Current"
    )


def upload_fixture(client, name: str, account_id: str | None = None):
    chosen = account_id or current_account_id(client)
    return client.post(
        "/imports/csv",
        data={"account_id": chosen},
        files={"file": (name, fixture_bytes(name), "text/csv")},
    )
