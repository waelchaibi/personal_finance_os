from datetime import date
from decimal import Decimal
from uuid import UUID

from app.models.account import Account
from app.models.import_row import ImportRow
from app.models.transaction import Transaction
from app.models.user import User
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


def _seed_ids(db_session) -> tuple[UUID, UUID]:
    user = db_session.query(User).one()
    account = (
        db_session.query(Account)
        .filter(Account.account_name == "Everyday Current")
        .one()
    )
    return user.id, account.id


def _add_imported_uncategorized(
    db_session,
    *,
    batch_id: UUID,
    description: str,
    source_row: int,
) -> Transaction:
    user_id, account_id = _seed_ids(db_session)
    row = Transaction(
        user_id=user_id,
        account_id=account_id,
        import_batch_id=batch_id,
        transaction_date=date(2026, 12, 4),
        booking_date=date(2026, 12, 4),
        description_original=description,
        merchant_normalized=None,
        amount=Decimal("-6.00"),
        currency="EUR",
        transaction_type="expense",
        category_id=None,
        is_internal_transfer=False,
        status="posted",
        source_reference=f"pdf:{batch_id}:{source_row}",
        deduplication_hash=f"synth-unsafe-{source_row}",
        categorization_source=None,
        categorization_confidence=None,
    )
    db_session.add(row)
    db_session.commit()
    db_session.refresh(row)
    return row


def test_recategorize_apply_skips_mixed_and_overlong_merchants(client, db_session) -> None:
    preview = _upload_neighbour_pdf(client)
    batch_id = UUID(preview["batch"]["id"])
    db_rows = (
        db_session.query(ImportRow).filter(ImportRow.import_batch_id == batch_id).all()
    )
    for row in db_rows:
        row.category_id = None
        row.categorization_source = None
        row.categorization_confidence = None
    db_session.commit()
    committed = client.post(f"/imports/{preview['batch']['id']}/commit")
    assert committed.status_code == 200

    mixed_description = (
        "FACTURE CARTE DU 021226 SYNTHMARKET SYNTHMARKET PARIS "
        "FACTURE CARTE DU 031226 SYNTHMARKET"
    )
    overlong_description = "SYNTHLONGMERCHANT " * 20
    mixed = _add_imported_uncategorized(
        db_session,
        batch_id=batch_id,
        description=mixed_description,
        source_row=90,
    )
    overlong = _add_imported_uncategorized(
        db_session,
        batch_id=batch_id,
        description=overlong_description,
        source_row=91,
    )
    assert len(overlong_description) > 200

    preview_result = client.get("/transactions/recategorize")
    assert preview_result.status_code == 200
    preview_body = preview_result.json()
    mixed_candidate = next(
        item
        for item in preview_body["candidates"]
        if item["transaction_id"] == str(mixed.id)
    )
    overlong_candidate = next(
        item
        for item in preview_body["candidates"]
        if item["transaction_id"] == str(overlong.id)
    )
    assert mixed_candidate["needs_review"] is True
    assert mixed_candidate["suggested_category_id"] is None
    assert overlong_candidate["needs_review"] is True
    assert overlong_candidate["suggested_category_id"] is None
    assert overlong_candidate["merchant_normalized"] is None

    applied = client.post("/transactions/recategorize")
    assert applied.status_code == 200
    body = applied.json()
    assert body["categorized_count"] >= 2
    assert body["needs_review_count"] >= 2

    db_session.refresh(mixed)
    db_session.refresh(overlong)
    assert mixed.description_original == mixed_description
    assert mixed.category_id is None
    assert mixed.merchant_normalized is None
    assert overlong.description_original == overlong_description
    assert overlong.category_id is None
    assert overlong.merchant_normalized is None
    market = next(
        row
        for row in client.get("/transactions").json()
        if row["description_original"] and "SYNTHMARKET" in row["description_original"]
        and "FACTURE CARTE DU 031226" not in row["description_original"]
    )
    assert market["category_id"] == _category_id(client, "Groceries")


def test_csv_preview_does_not_store_overlong_merchant(client) -> None:
    description = "SYNTHLONGMERCHANT " * 20
    uploaded = client.post(
        "/imports/csv",
        data={"account_id": current_account_id(client)},
        files={
            "file": (
                "overlong.csv",
                (
                    "Date,Description,Amount,Currency\n"
                    f"2026-11-09,{description.strip()},-3.00,EUR\n"
                ).encode(),
                "text/csv",
            )
        },
    )
    preview = client.post(
        f"/imports/{uploaded.json()['id']}/mapping", json=SIGNED_MAPPING
    )
    assert preview.status_code == 200
    row = preview.json()["rows"][0]
    assert row["description_original"] == description.strip()
    assert row["category_id"] is None
    assert row["merchant_normalized"] is None
    assert any("too long" in warning for warning in row["warnings"])
