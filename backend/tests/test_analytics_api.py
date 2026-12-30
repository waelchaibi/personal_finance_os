from datetime import date
from decimal import Decimal
from uuid import UUID

from app.core.money import as_money
from app.models.account import Account
from app.models.document import Document
from app.models.import_batch import ImportBatch
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.documents import DocumentRepository
from app.repositories.import_batches import ImportBatchRepository
from app.repositories.transactions import TransactionRepository
from sqlalchemy.orm import Session
from tests.fixtures.pdf.synthetic_bnp_builder import build_split_thousand_credit_pdf
from tests.import_helpers import current_account_id

SEEDED_RANGE = {"date_from": "2026-12-01", "date_to": "2026-12-31"}


def _independent_cash_flow(
    rows: list[dict[str, object]],
) -> tuple[Decimal, Decimal, Decimal, int, int]:
    cash = [row for row in rows if not row["is_internal_transfer"] and row["status"] == "posted"]
    transfers = [row for row in rows if row["is_internal_transfer"] and row["status"] == "posted"]
    income = sum(
        (Decimal(str(row["amount"])) for row in cash if Decimal(str(row["amount"])) > 0),
        Decimal("0.00"),
    )
    expenses = sum(
        (-Decimal(str(row["amount"])) for row in cash if Decimal(str(row["amount"])) < 0),
        Decimal("0.00"),
    )
    income = as_money(income)
    expenses = as_money(expenses)
    return income, expenses, as_money(income - expenses), len(cash), len(transfers)


def test_overview_matches_independent_seeded_sum(client) -> None:
    transactions = client.get("/transactions").json()
    income, expenses, net, count, transfers = _independent_cash_flow(transactions)
    response = client.get("/analytics/overview", params=SEEDED_RANGE)
    assert response.status_code == 200
    payload = response.json()
    assert payload["income"] == f"{income:.2f}"
    assert payload["expenses"] == f"{expenses:.2f}"
    assert payload["net_cash_flow"] == f"{net:.2f}"
    assert payload["transaction_count"] == count
    assert payload["excluded_transfer_count"] == transfers
    assert payload["income"] == "2410.10"
    assert payload["expenses"] == "822.50"
    assert payload["net_cash_flow"] == "1587.60"
    assert payload["transaction_count"] == 4
    assert payload["excluded_transfer_count"] == 2
    assert isinstance(payload["income"], str)
    assert payload["consolidated_balance"]["kind"] == "unknown"
    assert payload["consolidated_balance"]["amount"] is None
    assert any(item["code"] == "refund_treatment" for item in payload["warnings"])


def test_overview_omitted_dates_use_min_max_posted(client) -> None:
    response = client.get("/analytics/overview")
    assert response.status_code == 200
    payload = response.json()
    assert payload["filters"]["date_from"] == "2026-12-01"
    assert payload["filters"]["date_to"] == "2026-12-15"
    assert payload["income"] == "2410.10"


def test_monthly_series_includes_empty_months(client) -> None:
    response = client.get(
        "/analytics/monthly",
        params={"date_from": "2026-11-01", "date_to": "2026-12-31"},
    )
    assert response.status_code == 200
    months = response.json()["months"]
    assert [row["month"] for row in months] == ["2026-11", "2026-12"]
    november = months[0]
    december = months[1]
    assert november["income"] == "0.00"
    assert november["expenses"] == "0.00"
    assert november["transaction_count"] == 0
    assert december["income"] == "2410.10"
    assert december["expenses"] == "822.50"
    assert december["net"] == "1587.60"


def test_category_spend_excludes_transfers_and_groups_uncategorized(
    client, db_session: Session, seeded_user: User
) -> None:
    accounts = AccountRepository(db_session).list_for_user(seeded_user.id)
    current = next(account for account in accounts if account.account_name == "Everyday Current")
    TransactionRepository(db_session).add(
        Transaction(
            user_id=seeded_user.id,
            account_id=current.id,
            transaction_date=date(2026, 12, 20),
            description_original="SYNTHETIC UNCATEGORIZED SHOP",
            amount=as_money("-12.00"),
            currency="EUR",
            transaction_type="expense",
            category_id=None,
            is_internal_transfer=False,
            status="posted",
        )
    )
    db_session.commit()

    response = client.get("/analytics/categories", params=SEEDED_RANGE)
    assert response.status_code == 200
    payload = response.json()
    names = {row["name"] for row in payload["categories"]}
    assert "Transfer" not in names
    assert "Uncategorized" in names
    uncategorized = next(row for row in payload["categories"] if row["name"] == "Uncategorized")
    assert uncategorized["total"] == "12.00"
    assert payload["expense_total"] == "834.50"
    groceries = next(row for row in payload["categories"] if row["name"] == "Groceries")
    assert groceries["total"] == "42.50"
    assert groceries["transaction_count"] == 1
    assert groceries["percent_of_expenses"] is not None
    assert isinstance(groceries["percent_of_expenses"], str)


def test_account_filter_and_consolidated_agree(client) -> None:
    accounts = {row["account_name"]: row["id"] for row in client.get("/accounts").json()}
    current = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": accounts["Everyday Current"]},
    ).json()
    savings = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": accounts["Savings Pocket"]},
    ).json()
    consolidated = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert current["income"] == "2400.00"
    assert current["expenses"] == "822.50"
    assert savings["income"] == "10.10"
    assert savings["expenses"] == "0.00"
    assert Decimal(current["income"]) + Decimal(savings["income"]) == Decimal(
        consolidated["income"]
    )
    assert Decimal(current["expenses"]) + Decimal(savings["expenses"]) == Decimal(
        consolidated["expenses"]
    )
    accounts_view = client.get("/analytics/accounts", params=SEEDED_RANGE).json()
    current_row = next(
        row for row in accounts_view["accounts"] if row["account_name"] == "Everyday Current"
    )
    savings_row = next(
        row for row in accounts_view["accounts"] if row["account_name"] == "Savings Pocket"
    )
    assert current_row["transfer_out"] == "200.00"
    assert savings_row["transfer_in"] == "200.00"
    assert accounts_view["consolidated_income"] == consolidated["income"]
    assert accounts_view["consolidated_excluded_transfer_count"] == 2


def test_flagged_transfers_do_not_inflate_income_or_expenses(client) -> None:
    payload = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert payload["income"] != "2610.10"
    assert payload["expenses"] != "1022.50"
    insights = client.get("/analytics/insights", params=SEEDED_RANGE).json()
    descriptions = {row["description_original"] for row in insights["largest_transactions"]}
    assert "SYNTHETIC TRANSFER TO SAVINGS" not in descriptions
    assert insights["largest_transactions"][0]["description_original"] == "SYNTHETIC RENT DECEMBER"


def test_likely_unflagged_transfer_pair_warns_without_excluding(
    client, db_session: Session, seeded_user: User
) -> None:
    accounts = AccountRepository(db_session).list_for_user(seeded_user.id)
    current = next(account for account in accounts if account.account_name == "Everyday Current")
    savings = next(account for account in accounts if account.account_name == "Savings Pocket")
    transactions = TransactionRepository(db_session)
    transactions.add(
        Transaction(
            user_id=seeded_user.id,
            account_id=current.id,
            transaction_date=date(2026, 12, 18),
            description_original="SYNTHETIC UNFLAGGED OUT",
            amount=as_money("-15.00"),
            currency="EUR",
            transaction_type="expense",
            is_internal_transfer=False,
            status="posted",
        )
    )
    transactions.add(
        Transaction(
            user_id=seeded_user.id,
            account_id=savings.id,
            transaction_date=date(2026, 12, 18),
            description_original="SYNTHETIC UNFLAGGED IN",
            amount=as_money("15.00"),
            currency="EUR",
            transaction_type="income",
            is_internal_transfer=False,
            status="posted",
        )
    )
    db_session.commit()
    payload = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert any(item["code"] == "likely_unflagged_transfers" for item in payload["warnings"])
    assert payload["income"] == "2425.10"
    assert payload["expenses"] == "837.50"


def test_unlinked_refund_counts_as_income(client, db_session: Session, seeded_user: User) -> None:
    accounts = AccountRepository(db_session).list_for_user(seeded_user.id)
    current = next(account for account in accounts if account.account_name == "Everyday Current")
    TransactionRepository(db_session).add(
        Transaction(
            user_id=seeded_user.id,
            account_id=current.id,
            transaction_date=date(2026, 12, 21),
            description_original="SYNTHETIC GROCERY REFUND",
            amount=as_money("5.00"),
            currency="EUR",
            transaction_type="income",
            is_internal_transfer=False,
            status="posted",
        )
    )
    db_session.commit()
    payload = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert payload["income"] == "2415.10"
    assert payload["expenses"] == "822.50"
    categories = client.get("/analytics/categories", params=SEEDED_RANGE).json()
    groceries = next(row for row in categories["categories"] if row["name"] == "Groceries")
    assert groceries["total"] == "42.50"


def test_mixed_currencies_are_not_summed(client, db_session: Session, seeded_user: User) -> None:
    AccountRepository(db_session).add(
        Account(
            user_id=seeded_user.id,
            institution_name="Synthetic Bank",
            account_name="USD Pocket",
            account_type="checking",
            currency="USD",
            opening_balance=as_money("10.00"),
            is_active=True,
        )
    )
    db_session.commit()
    payload = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert payload["income"] is None
    assert payload["expenses"] is None
    assert payload["net_cash_flow"] is None
    assert any(item["code"] == "mixed_currency" for item in payload["warnings"])
    usd = next(row for row in client.get("/accounts").json() if row["account_name"] == "USD Pocket")
    single = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": usd["id"]},
    ).json()
    assert single["income"] == "0.00"
    assert single["filters"]["currency"] == "USD"


def test_date_boundaries_are_inclusive(client) -> None:
    included = client.get(
        "/analytics/overview",
        params={"date_from": "2026-12-01", "date_to": "2026-12-01"},
    ).json()
    assert included["income"] == "2400.00"
    assert included["transaction_count"] == 1
    excluded = client.get(
        "/analytics/overview",
        params={"date_from": "2026-12-02", "date_to": "2026-12-02"},
    ).json()
    assert excluded["income"] == "0.00"
    assert excluded["transaction_count"] == 0
    inverted = client.get(
        "/analytics/overview",
        params={"date_from": "2026-12-31", "date_to": "2026-12-01"},
    )
    assert inverted.status_code == 400


def test_empty_range_returns_zeros_and_warning(client) -> None:
    payload = client.get(
        "/analytics/overview",
        params={"date_from": "2020-01-01", "date_to": "2020-01-31"},
    ).json()
    assert payload["income"] == "0.00"
    assert payload["expenses"] == "0.00"
    assert payload["transaction_count"] == 0
    assert payload["consolidated_balance"]["amount"] is None
    assert any(item["code"] == "empty_range" for item in payload["warnings"])
    categories = client.get(
        "/analytics/categories",
        params={"date_from": "2020-01-01", "date_to": "2020-01-31"},
    ).json()
    assert categories["categories"] == []
    assert any(item["code"] == "zero_expenses" for item in categories["warnings"])


def test_pending_excluded_unless_requested(client, db_session: Session, seeded_user: User) -> None:
    accounts = AccountRepository(db_session).list_for_user(seeded_user.id)
    current = next(account for account in accounts if account.account_name == "Everyday Current")
    TransactionRepository(db_session).add(
        Transaction(
            user_id=seeded_user.id,
            account_id=current.id,
            transaction_date=date(2026, 12, 22),
            description_original="SYNTHETIC PENDING CARD",
            amount=as_money("-9.00"),
            currency="EUR",
            transaction_type="expense",
            is_internal_transfer=False,
            status="pending",
        )
    )
    db_session.commit()
    posted = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    assert posted["expenses"] == "822.50"
    pending = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "include_pending": "true"},
    ).json()
    assert pending["expenses"] == "831.50"


def test_other_users_account_is_hidden(client, other_user_account: Account) -> None:
    response = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": str(other_user_account.id)},
    )
    assert response.status_code == 404


def test_recorded_balance_requires_stored_closing_and_as_of(
    client, db_session: Session, seeded_user: User
) -> None:
    account_id = current_account_id(client)
    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={
            "file": (
                "synthetic_split.pdf",
                build_split_thousand_credit_pdf(),
                "application/pdf",
            )
        },
    )
    assert uploaded.status_code == 200
    preview = uploaded.json()
    batch_id = preview["batch"]["id"]
    for row in preview["rows"]:
        if row["review_status"] == "pending":
            client.patch(
                f"/imports/{batch_id}/rows/{row['id']}",
                json={"review_status": "accepted"},
            )
    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200

    document_id = preview["batch"]["document_id"]
    document = DocumentRepository(db_session).get_for_user(seeded_user.id, UUID(document_id))
    assert document is not None
    db_session.refresh(document)
    assert document.recorded_opening_balance == Decimal("-10.00")
    assert document.recorded_closing_balance == Decimal("1224.56")
    assert document.recorded_opening_as_of == date(2026, 12, 1)
    assert document.recorded_closing_as_of == date(2026, 12, 2)
    assert document.statement_period_start == date(2026, 12, 1)
    assert document.statement_period_end == date(2026, 12, 2)

    overview = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": account_id},
    ).json()
    recorded = overview["accounts"][0]["recorded_balance"]
    calculated = overview["accounts"][0]["calculated_balance"]
    assert recorded["kind"] == "recorded"
    assert recorded["amount"] == "1224.56"
    assert recorded["as_of"] == "2026-12-02"
    assert calculated["kind"] == "unknown"
    assert calculated["amount"] is None
    summed = sum(
        Decimal(row["amount"])
        for row in client.get("/transactions", params={"account_id": account_id}).json()
    )
    assert recorded["amount"] != f"{summed:.2f}"


def test_calculated_balance_stays_unknown_without_opening_as_of(client) -> None:
    payload = client.get("/analytics/overview", params=SEEDED_RANGE).json()
    for account in payload["accounts"]:
        assert account["calculated_balance"]["kind"] == "unknown"
        assert account["calculated_balance"]["amount"] is None
        assert account["displayed_balance"]["kind"] == "unknown"


def test_calculated_balance_when_opening_as_of_and_coverage_exist(
    client, db_session: Session, seeded_user: User
) -> None:
    accounts = AccountRepository(db_session).list_for_user(seeded_user.id)
    current = next(account for account in accounts if account.account_name == "Everyday Current")
    current.opening_balance_as_of = date(2026, 11, 30)
    documents = DocumentRepository(db_session)
    batches = ImportBatchRepository(db_session)
    document = documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=current.id,
            original_filename="synthetic-coverage.pdf",
            mime_type="application/pdf",
            storage_key="synthetic-coverage",
            file_hash="coverage-hash",
            statement_period_start=date(2026, 11, 30),
            statement_period_end=date(2026, 12, 31),
            recorded_opening_balance=as_money("1250.00"),
            recorded_closing_balance=as_money("2627.50"),
            recorded_opening_as_of=date(2026, 11, 30),
            recorded_closing_as_of=date(2026, 12, 31),
            processing_status="committed",
        )
    )
    batches.add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=current.id,
            document_id=document.id,
            source_type="pdf",
            status="committed",
            row_count=0,
        )
    )
    db_session.commit()
    overview = client.get(
        "/analytics/overview",
        params={**SEEDED_RANGE, "account_id": str(current.id)},
    ).json()
    calculated = overview["accounts"][0]["calculated_balance"]
    # 1250.00 + 2400.00 - 42.50 - 780.00 - 200.00 = 2627.50
    assert calculated["kind"] == "calculated"
    assert calculated["amount"] == "2627.50"
    assert calculated["as_of"] == "2026-12-31"


def test_insights_are_arithmetic_only(client) -> None:
    payload = client.get("/analytics/insights", params=SEEDED_RANGE).json()
    assert payload["average_monthly_income"] == "2410.10"
    assert payload["average_monthly_expenses"] == "822.50"
    assert payload["highest_spending_categories"][0]["name"] == "Housing"
    assert payload["previous_period"]["date_from"] == "2026-11-01"
    assert payload["previous_period"]["date_to"] == "2026-11-30"
    assert payload["monthly_spending_trend"][0]["month"] == "2026-12"
    assert "forecast" not in payload
