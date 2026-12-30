from decimal import Decimal

from tests.fixtures.pdf.synthetic_bnp_builder import build_known_totals_pdf
from tests.import_helpers import current_account_id


def test_synthetic_pdf_preview_and_idempotent_reimport(client) -> None:
    account_id = current_account_id(client)
    payload = build_known_totals_pdf()
    before = len(client.get("/transactions").json())

    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert uploaded.status_code == 200
    preview = uploaded.json()
    assert preview["batch"]["source_type"] == "pdf"
    assert preview["batch"]["status"] == "needs_review"
    assert len(preview["rows"]) == 2
    assert all(row["source_page"] == 1 for row in preview["rows"])
    assert {row["amount"] for row in preview["rows"]} == {"-3.50", "120.00"}
    total = sum(Decimal(row["amount"]) for row in preview["rows"])
    assert total == Decimal("116.50")

    batch_id = preview["batch"]["id"]
    for row in preview["rows"]:
        if row["review_status"] == "pending":
            client.patch(
                f"/imports/{batch_id}/rows/{row['id']}",
                json={"review_status": "accepted"},
            )
    committed = client.post(f"/imports/{batch_id}/commit")
    assert committed.status_code == 200
    assert committed.json()["imported_count"] == 2

    after = [
        row
        for row in client.get("/transactions", params={"account_id": account_id}).json()
        if row["description_original"].startswith("SYNTHETIC PDF")
    ]
    assert len(after) == 2
    assert len(client.get("/transactions").json()) == before + 2

    reused = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert reused.status_code == 200
    assert reused.json()["batch"]["reused"] is True
    recommit = client.post(f"/imports/{batch_id}/commit")
    assert recommit.status_code == 200
    assert recommit.json()["imported_count"] == 2
    assert len(client.get("/transactions").json()) == before + 2


def test_pdf_still_rejected_on_csv_route(client) -> None:
    response = client.post(
        "/imports/csv",
        data={"account_id": current_account_id(client)},
        files={"file": ("x.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert response.status_code == 400