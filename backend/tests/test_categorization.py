from decimal import Decimal
from uuid import UUID

from app.models.import_row import ImportRow
from tests.fixtures.pdf.synthetic_bnp_builder import build_neighbour_libelle_pdf
from tests.import_helpers import SIGNED_MAPPING, current_account_id, upload_fixture


def _category_id(client, name: str) -> str:
    categories = client.get("/categories").json()
    return next(item["id"] for item in categories if item["name"] == name)


def _upload_neighbour_pdf(client):
    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": current_account_id(client)},
        files={
            "file": (
                "synthetic_neighbour.pdf",
                build_neighbour_libelle_pdf(),
                "application/pdf",
            )
        },
    )
    assert uploaded.status_code == 200
    return uploaded.json()


def test_starter_categories_include_spending_catalog(client) -> None:
    names = {item["name"] for item in client.get("/categories").json()}
    for required in ("Groceries", "Dining", "Shopping", "Fees", "Subscriptions"):
        assert required in names


def test_neighbour_pdf_preview_keeps_merchants_apart_and_suggests_categories(client) -> None:
    preview = _upload_neighbour_pdf(client)
    rows = preview["rows"]
    assert len(rows) == 2
    first = rows[0]["description_original"]
    second = rows[1]["description_original"]
    assert "SYNTHMARKET" in first and "SYNTHCAFE" not in first
    assert "SYNTHCAFE" in second and "SYNTHMARKET" not in second
    assert rows[0]["category_id"] == _category_id(client, "Groceries")
    assert rows[1]["category_id"] == _category_id(client, "Dining")
    assert rows[0]["categorization_source"] == "merchant_catalog"
    assert Decimal(str(rows[0]["categorization_confidence"])) >= Decimal("0.7000")
    assert rows[0]["merchant_normalized"]
    assert "synthmarket" in rows[0]["merchant_normalized"]
    assert "carte" not in rows[0]["merchant_normalized"]
    assert "synthcafe" in rows[1]["merchant_normalized"]
    assert "carte" not in rows[1]["merchant_normalized"]


def test_preview_override_and_manual_clear_are_sticky(client) -> None:
    preview = _upload_neighbour_pdf(client)
    batch_id = preview["batch"]["id"]
    row = preview["rows"][0]
    shopping = _category_id(client, "Shopping")
    patched = client.patch(
        f"/imports/{batch_id}/rows/{row['id']}",
        json={"category_id": shopping},
    )
    assert patched.status_code == 200
    assert patched.json()["category_id"] == shopping
    assert patched.json()["categorization_source"] == "manual"

    cleared = client.patch(
        f"/imports/{batch_id}/rows/{row['id']}",
        json={"clear_category": True},
    )
    assert cleared.json()["category_id"] is None
    assert cleared.json()["categorization_source"] == "manual"

    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200
    imported = [
        item
        for item in client.get("/transactions").json()
        if item["description_original"] and "SYNTHMARKET" in item["description_original"]
    ]
    assert imported[0]["category_id"] is None
    assert imported[0]["categorization_source"] == "manual"
    recategorize = client.get("/transactions/recategorize").json()
    assert all(item["transaction_id"] != imported[0]["id"] for item in recategorize["candidates"])


def test_saved_rule_applies_to_later_import_only(client) -> None:
    groceries = _category_id(client, "Groceries")
    created = client.post(
        "/categorization/rules",
        json={
            "category_id": groceries,
            "pattern": "synthunique",
            "match_field": "description",
            "match_type": "contains",
        },
    )
    assert created.status_code == 200
    uploaded = upload_fixture(client, "known_signed.csv")
    batch_id = uploaded.json()["id"]
    mapped = client.post(f"/imports/{batch_id}/mapping", json=SIGNED_MAPPING)
    salary = next(
        row for row in mapped.json()["rows"] if "SALARY" in row["description_original"]
    )
    assert salary["category_id"] == _category_id(client, "Salary")

    later = client.post(
        "/imports/csv",
        data={"account_id": current_account_id(client)},
        files={
            "file": (
                "rule.csv",
                b"Date,Description,Amount,Currency\n2026-11-08,SYNTHUNIQUE SHOP,-3.00,EUR\n",
                "text/csv",
            )
        },
    )
    later_id = later.json()["id"]
    preview = client.post(f"/imports/{later_id}/mapping", json=SIGNED_MAPPING).json()
    assert preview["rows"][0]["category_id"] == groceries
    assert preview["rows"][0]["categorization_source"] == "user_rule"


def test_recategorize_updates_uncategorized_imported_rows_only(
    client, db_session
) -> None:
    seed_row = next(
        row
        for row in client.get("/transactions").json()
        if row["description_original"].startswith("SYNTHETIC SALARY")
    )
    preview = _upload_neighbour_pdf(client)
    batch_id = preview["batch"]["id"]
    db_rows = (
        db_session.query(ImportRow).filter(ImportRow.import_batch_id == UUID(batch_id)).all()
    )
    for row in db_rows:
        row.category_id = None
        row.categorization_source = None
        row.categorization_confidence = None
    db_session.commit()
    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200

    before = client.get("/transactions/recategorize").json()
    assert before["candidate_count"] >= 2
    applied = client.post("/transactions/recategorize").json()
    assert applied["categorized_count"] >= 2
    after_seed = next(
        row
        for row in client.get("/transactions").json()
        if row["description_original"].startswith("SYNTHETIC SALARY")
    )
    assert after_seed["category_id"] == seed_row["category_id"]
    assert after_seed["categorization_source"] == "seed"
    market = next(
        row
        for row in client.get("/transactions").json()
        if row["description_original"] and "SYNTHMARKET" in row["description_original"]
    )
    assert market["category_id"] == _category_id(client, "Groceries")
    assert market["categorization_source"] == "merchant_catalog"
    assert market["is_internal_transfer"] is False
    assert "remain_uncategorized_count" in applied
    assert "needs_review_count" in applied
