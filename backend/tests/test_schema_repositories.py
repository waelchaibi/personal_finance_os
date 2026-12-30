import hashlib
from datetime import date

from app.models.document import Document
from app.models.import_batch import ImportBatch
from app.models.user import User
from app.repositories.accounts import AccountRepository
from app.repositories.documents import DocumentRepository
from app.repositories.import_batches import ImportBatchRepository
from app.repositories.users import UserRepository
from sqlalchemy import inspect
from sqlalchemy.orm import Session


def test_ledger_tables_exist(db_session: Session) -> None:
    tables = set(inspect(db_session.get_bind()).get_table_names())
    assert {
        "users",
        "accounts",
        "categories",
        "documents",
        "import_batches",
        "transactions",
    }.issubset(tables)


def test_document_and_import_batch_repositories_are_user_scoped(
    db_session: Session, seeded_user: User
) -> None:
    owned = AccountRepository(db_session).list_for_user(seeded_user.id)[0]
    other = UserRepository(db_session).add(
        User(email="docs-other@localhost.example", display_name="Docs Other")
    )
    documents = DocumentRepository(db_session)
    batches = ImportBatchRepository(db_session)
    document = documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=owned.id,
            original_filename="synthetic-statement.txt",
            mime_type="text/plain",
            storage_key="seed/synthetic-statement",
            file_hash="abc123",
            statement_period_start=date(2026, 12, 1),
            statement_period_end=date(2026, 12, 31),
            processing_status="stored",
        )
    )
    batch = batches.add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=owned.id,
            document_id=document.id,
            source_type="manual",
            status="committed",
            row_count=0,
        )
    )
    db_session.commit()

    assert documents.get_for_user(seeded_user.id, document.id) is not None
    assert documents.get_for_user(other.id, document.id) is None
    assert batches.get_for_user(seeded_user.id, batch.id) is not None
    assert batches.get_for_user(other.id, batch.id) is None


def test_batch_lookup_by_account_file_hash_ignores_orphan_document(
    db_session: Session, seeded_user: User
) -> None:
    owned = AccountRepository(db_session).list_for_user(seeded_user.id)[0]
    documents = DocumentRepository(db_session)
    batches = ImportBatchRepository(db_session)
    file_hash = hashlib.sha256(b"synthetic-or-hash-fixture").hexdigest()
    linked = documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=owned.id,
            original_filename="linked.pdf",
            mime_type="application/pdf",
            storage_key="linked.pdf",
            file_hash=file_hash,
            processing_status="stored",
        )
    )
    active = batches.add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=owned.id,
            document_id=linked.id,
            source_type="pdf",
            status="committed",
            row_count=1,
        )
    )
    documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=owned.id,
            original_filename="orphan.pdf",
            mime_type="application/pdf",
            storage_key="orphan.pdf",
            file_hash=file_hash,
            processing_status="stored",
        )
    )
    db_session.commit()

    found = batches.get_for_user_account_file_hash(seeded_user.id, owned.id, file_hash)
    assert found is not None
    assert found.id == active.id


def test_batch_lookup_prefers_committed_over_newer_preview_batch(
    db_session: Session, seeded_user: User
) -> None:
    owned = AccountRepository(db_session).list_for_user(seeded_user.id)[0]
    documents = DocumentRepository(db_session)
    batches = ImportBatchRepository(db_session)
    file_hash = hashlib.sha256(b"synthetic-two-batches-same-hash").hexdigest()
    doc_a = documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=owned.id,
            original_filename="a.pdf",
            mime_type="application/pdf",
            storage_key="a.pdf",
            file_hash=file_hash,
            processing_status="committed",
        )
    )
    committed = batches.add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=owned.id,
            document_id=doc_a.id,
            source_type="pdf",
            status="committed",
            row_count=1,
        )
    )
    doc_b = documents.add(
        Document(
            user_id=seeded_user.id,
            account_id=owned.id,
            original_filename="b.pdf",
            mime_type="application/pdf",
            storage_key="b.pdf",
            file_hash=file_hash,
            processing_status="needs_review",
        )
    )
    batches.add(
        ImportBatch(
            user_id=seeded_user.id,
            account_id=owned.id,
            document_id=doc_b.id,
            source_type="pdf",
            status="needs_review",
            row_count=1,
        )
    )
    db_session.commit()

    found = batches.get_for_user_account_file_hash(seeded_user.id, owned.id, file_hash)
    assert found is not None
    assert found.id == committed.id
