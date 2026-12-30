from decimal import Decimal
from uuid import UUID

from app.models.user import User
from app.repositories.import_batches import ImportBatchRepository
from tests.import_helpers import (
    DEBIT_CREDIT_MAPPING,
    SIGNED_MAPPING,
    current_account_id,
    upload_fixture,
)


def _preview_total(rows: list[dict]) -> Decimal:
    total = Decimal("0.00")
    for row in rows:
        if row["amount"] is not None:
            total += Decimal(row["amount"])
    return total


def test_known_signed_fixture_imports_and_totals_match(client) -> None:
    uploaded = upload_fixture(client, "known_signed.csv")
    assert uploaded.status_code == 200
    batch_id = uploaded.json()["id"]
    mapped = client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    assert mapped.status_code == 200
    preview = mapped.json()
    assert preview["batch"]["invalid_count"] == 0
    amounts = [row["amount"] for row in preview["rows"]]
    assert amounts == ["1500.00", "-32.40", "-4.50"]
    assert _preview_total(preview["rows"]) == Decimal("1463.10")

    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200
    assert committed.json()["imported_count"] == 3

    account_id = current_account_id(client)
    imported = [
        row
        for row in client.get("/transactions", params={"account_id": account_id}).json()
        if row["description_original"].startswith("SYNTHETIC CSV")
    ]
    assert {row["amount"] for row in imported} == {"1500.00", "-32.40", "-4.50"}
    assert sum((Decimal(row["amount"]) for row in imported), Decimal("0.00")) == Decimal("1463.10")
    assert all(isinstance(row["amount"], str) for row in imported)


def test_debit_credit_fixture_matches_signed_totals(client) -> None:
    uploaded = upload_fixture(client, "known_debit_credit.csv")
    batch_id = uploaded.json()["id"]
    mapped = client.post(f"/imports/{batch_id}/mapping", json=DEBIT_CREDIT_MAPPING)
    assert mapped.status_code == 200
    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200
    imported = [
        row
        for row in client.get("/transactions").json()
        if row["description_original"].startswith("SYNTHETIC CSV")
    ]
    assert sum((Decimal(row["amount"]) for row in imported), Decimal("0.00")) == Decimal("1463.10")


def test_invalid_rows_are_reported_and_block_commit(client) -> None:
    before = len(client.get("/transactions").json())
    uploaded = upload_fixture(client, "invalid_rows.csv")
    batch_id = uploaded.json()["id"]
    mapped = client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    assert mapped.status_code == 200
    preview = mapped.json()
    invalid = [row for row in preview["rows"] if row["review_status"] == "invalid"]
    valid = [row for row in preview["rows"] if row["review_status"] != "invalid"]
    assert len(invalid) == 4
    assert len(valid) == 1
    assert valid[0]["description_original"] == "SYNTHETIC VALID AFTER INVALID"
    assert any(row["warnings"] for row in invalid)

    blocked = client.post(f"/imports/{batch_id}/commit")
    assert blocked.status_code == 400
    after = client.get("/transactions").json()
    assert len(after) == before
    assert all(row["description_original"] != "SYNTHETIC VALID AFTER INVALID" for row in after)


def test_pdf_upload_is_rejected_on_csv_route_without_ledger_write(client) -> None:
    before = len(client.get("/transactions").json())
    response = client.post(
        "/imports/csv",
        data={"account_id": current_account_id(client)},
        files={"file": ("statement.pdf", b"%PDF-1.4 synthetic non-statement", "application/pdf")},
    )
    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]
    assert len(client.get("/transactions").json()) == before
    assert client.get("/imports").json() == []


def test_import_history_lists_committed_batch(client) -> None:
    uploaded = upload_fixture(client, "known_signed.csv")
    batch_id = uploaded.json()["id"]
    client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    client.post(f"/imports/{batch_id}/commit")
    history = client.get("/imports")
    assert history.status_code == 200
    assert history.json()[0]["status"] == "committed"
    assert history.json()[0]["original_filename"] == "known_signed.csv"


def test_other_user_cannot_read_import(
    client, other_user_account, db_session, seeded_user: User
) -> None:
    uploaded = upload_fixture(client, "known_signed.csv")
    batch_id = uploaded.json()["id"]
    repo = ImportBatchRepository(db_session)
    foreign = repo.get_for_user(other_user_account.user_id, UUID(batch_id))
    assert foreign is None
    assert repo.get_for_user(seeded_user.id, UUID(batch_id)) is not None
