import uuid
from decimal import Decimal

from app.models.document import Document
from app.models.import_batch import ImportBatch
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.repositories.import_batches import ImportBatchRepository
from sqlalchemy.orm import Session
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


def test_pdf_reupload_reuses_batch_when_hash_hits_orphan_document(
    client, db_session: Session, seeded_user: User
) -> None:
    """Reuse must follow account file hash to an existing batch, not only the first document row."""
    account_id = current_account_id(client)
    payload = build_known_totals_pdf()
    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert uploaded.status_code == 200
    batch_id = uploaded.json()["batch"]["id"]
    batch = ImportBatchRepository(db_session).get_for_user(
        seeded_user.id, uuid.UUID(batch_id)
    )
    assert batch is not None
    document = DocumentRepository(db_session).get_for_user(seeded_user.id, batch.document_id)
    assert document is not None

    DocumentRepository(db_session).add(
        Document(
            user_id=seeded_user.id,
            account_id=document.account_id,
            original_filename="orphan-synthetic.pdf",
            mime_type="application/pdf",
            storage_key=f"orphan-{uuid.uuid4().hex}.pdf",
            file_hash=document.file_hash,
            detected_format="pdf",
            processing_status="stored",
            extraction_method=None,
        )
    )
    db_session.commit()

    reused = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert reused.status_code == 200
    body = reused.json()
    assert body["batch"]["reused"] is True
    assert body["batch"]["id"] == batch_id


def test_pdf_reupload_reuses_committed_batch_over_later_needs_review_duplicate(
    client, db_session: Session, seeded_user: User
) -> None:
    account_id = current_account_id(client)
    payload = build_known_totals_pdf()
    uploaded = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert uploaded.status_code == 200
    committed_batch_id = uploaded.json()["batch"]["id"]
    for row in uploaded.json()["rows"]:
        if row["review_status"] == "pending":
            client.patch(
                f"/imports/{committed_batch_id}/rows/{row['id']}",
                json={"review_status": "accepted"},
            )
    commit = client.post(f"/imports/{committed_batch_id}/commit")
    assert commit.status_code == 200

    committed_batch = ImportBatchRepository(db_session).get_for_user(
        seeded_user.id, uuid.UUID(committed_batch_id)
    )
    assert committed_batch is not None
    document = DocumentRepository(db_session).get_for_user(
        seeded_user.id, committed_batch.document_id
    )
    assert document is not None

    stray_document = DocumentRepository(db_session).add(
        Document(
            user_id=seeded_user.id,
            account_id=document.account_id,
            original_filename="duplicate-synthetic.pdf",
            mime_type="application/pdf",
            storage_key=f"duplicate-{uuid.uuid4().hex}.pdf",
            file_hash=document.file_hash,
            detected_format="pdf",
            processing_status="needs_review",
        )
    )
    ImportBatchRepository(db_session).add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=document.account_id,
            document_id=stray_document.id,
            source_type="pdf",
            status="needs_review",
            row_count=2,
        )
    )
    db_session.commit()

    reused = client.post(
        "/imports/pdf",
        data={"account_id": account_id},
        files={"file": ("synthetic_bnp.pdf", payload, "application/pdf")},
    )
    assert reused.status_code == 200
    body = reused.json()
    assert body["batch"]["reused"] is True
    assert body["batch"]["id"] == committed_batch_id
    assert body["batch"]["status"] == "committed"


def test_pdf_still_rejected_on_csv_route(client) -> None:
    response = client.post(
        "/imports/csv",
        data={"account_id": current_account_id(client)},
        files={"file": ("x.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert response.status_code == 400