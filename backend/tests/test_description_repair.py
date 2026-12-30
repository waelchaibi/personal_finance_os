from decimal import Decimal
from uuid import UUID

from app.ingestion.dedup import fingerprint
from app.models.transaction import Transaction
from tests.fixtures.pdf.synthetic_bnp_builder import build_neighbour_libelle_pdf
from tests.import_helpers import current_account_id

MIXED_MARKET = (
    "FACTURE CARTE DU 021226 SYNTHMARKET SYNTHMARKET PARIS "
    "FACTURE CARTE DU 031226 SYNTHCAFE"
)
MIXED_CAFE = "SYNTHMARKET PARIS FACTURE CARTE DU 031226 SYNTHCAFE SYNTHCAFE PARIS"


def _category_id(client, name: str) -> str:
    categories = client.get("/categories").json()
    return next(item["id"] for item in categories if item["name"] == name)


def _commit_neighbour_pdf(client):
    payload = build_neighbour_libelle_pdf()
    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": current_account_id(client)},
        files={
            "file": (
                "synthetic_neighbour.pdf",
                payload,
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
    return preview, committed.json(), payload


def _imported_neighbour_rows(client):
    return [
        row
        for row in client.get("/transactions").json()
        if row["description_original"]
        and (
            "SYNTHMARKET" in row["description_original"]
            or "SYNTHCAFE" in row["description_original"]
        )
    ]


def _force_mixed_descriptions(db_session) -> None:
    rows = (
        db_session.query(Transaction)
        .filter(Transaction.import_batch_id.is_not(None))
        .all()
    )
    for row in rows:
        if "SYNTHMARKET" in row.description_original:
            row.description_original = MIXED_MARKET
        elif "SYNTHCAFE" in row.description_original:
            row.description_original = MIXED_CAFE
        else:
            continue
        row.merchant_normalized = None
        row.category_id = None
        row.categorization_source = None
        row.categorization_confidence = None
        row.deduplication_hash = fingerprint(
            account_id=row.account_id,
            transaction_date=row.transaction_date,
            booking_date=row.booking_date,
            amount=row.amount,
            currency=row.currency,
            description_original=row.description_original,
        )
    db_session.commit()


def test_description_repair_requires_confirmation(client, db_session) -> None:
    _commit_neighbour_pdf(client)
    _force_mixed_descriptions(db_session)
    preview = client.get("/transactions/description-repair")
    assert preview.status_code == 200
    assert preview.json()["changed_count"] == 2
    refused = client.post("/transactions/description-repair", json={"confirm": False})
    assert refused.status_code == 400
    remaining = _imported_neighbour_rows(client)
    assert {row["description_original"] for row in remaining} == {MIXED_MARKET, MIXED_CAFE}


def test_confirmed_repair_rewrites_descriptions_and_keeps_ledger_stable(
    client, db_session
) -> None:
    preview, _committed, payload = _commit_neighbour_pdf(client)
    before_rows = {row["id"]: row for row in _imported_neighbour_rows(client)}
    _force_mixed_descriptions(db_session)
    market = next(
        row
        for row in _imported_neighbour_rows(client)
        if row["description_original"] == MIXED_MARKET
    )
    shopping = _category_id(client, "Shopping")
    patched = client.patch(
        f"/transactions/{market['id']}",
        json={"category_id": shopping},
    )
    assert patched.status_code == 200

    repair_preview = client.get("/transactions/description-repair").json()
    assert repair_preview["changed_count"] == 2
    applied = client.post("/transactions/description-repair", json={"confirm": True})
    assert applied.status_code == 200
    body = applied.json()
    assert body["applied"] is True
    assert body["changed_count"] == 2

    after_rows = {row["id"]: row for row in _imported_neighbour_rows(client)}
    repaired_market = after_rows[market["id"]]
    assert "SYNTHMARKET" in repaired_market["description_original"]
    assert "SYNTHCAFE" not in repaired_market["description_original"]
    cafe = next(
        row
        for row in after_rows.values()
        if row["id"] != market["id"]
    )
    assert "SYNTHCAFE" in cafe["description_original"]
    assert "SYNTHMARKET" not in cafe["description_original"]
    assert repaired_market["category_id"] == shopping
    assert repaired_market["categorization_source"] == "manual"
    for row_id, before in before_rows.items():
        after = after_rows[row_id]
        assert after["amount"] == before["amount"]
        assert after["transaction_date"] == before["transaction_date"]
        assert after["account_id"] == before["account_id"]

    stored = db_session.get(Transaction, UUID(market["id"]))
    assert stored is not None
    assert stored.deduplication_hash == fingerprint(
        account_id=stored.account_id,
        transaction_date=stored.transaction_date,
        booking_date=stored.booking_date,
        amount=stored.amount,
        currency=stored.currency,
        description_original=stored.description_original,
    )
    audits = client.get("/transactions/description-repair/audits").json()
    assert len(audits) == 2
    assert {item["previous_description"] for item in audits} == {MIXED_MARKET, MIXED_CAFE}

    before_count = len(client.get("/transactions").json())
    reused = client.post(
        "/imports/pdf",
        data={"account_id": current_account_id(client)},
        files={"file": ("synthetic_neighbour.pdf", payload, "application/pdf")},
    )
    assert reused.status_code == 200
    assert reused.json()["batch"]["reused"] is True
    recommit = client.post(f"/imports/{preview['batch']['id']}/commit")
    assert recommit.status_code == 200
    assert len(client.get("/transactions").json()) == before_count

    regenerated = client.post(
        "/imports/pdf",
        data={"account_id": current_account_id(client)},
        files={
            "file": (
                "synthetic_neighbour_again.pdf",
                build_neighbour_libelle_pdf(),
                "application/pdf",
            )
        },
    )
    assert regenerated.status_code == 200
    regenerated_body = regenerated.json()
    if not regenerated_body["batch"]["reused"]:
        assert all(
            row["duplicate_status"] == "exact" for row in regenerated_body["rows"]
        )
        regenerated_commit = client.post(
            f"/imports/{regenerated_body['batch']['id']}/commit"
        )
        assert regenerated_commit.status_code == 200
    assert len(client.get("/transactions").json()) == before_count

    cafe_row = db_session.get(Transaction, UUID(cafe["id"]))
    assert cafe_row is not None
    cafe_row.category_id = None
    cafe_row.categorization_source = None
    cafe_row.categorization_confidence = None
    db_session.commit()
    recategorized = client.post("/transactions/recategorize")
    assert recategorized.status_code == 200
    cafe_after = next(
        row for row in client.get("/transactions").json() if row["id"] == cafe["id"]
    )
    assert cafe_after["category_id"] == _category_id(client, "Dining")
    market_after = next(
        row for row in client.get("/transactions").json() if row["id"] == market["id"]
    )
    assert market_after["category_id"] == shopping
    assert Decimal(cafe_after["amount"]) == Decimal("-4.50")
