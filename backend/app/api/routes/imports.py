import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.ingestion.csv.mapping import CsvMapping
from app.models.user import User
from app.schemas.import_batch import ImportBatchRead, ImportCommitRead, ImportPreviewRead
from app.schemas.import_row import ImportRowRead, ImportRowUpdate
from app.services.imports.service import ImportError, ImportService

router = APIRouter(tags=["imports"])


def _raise(error: ImportError) -> None:
    raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.get("/imports", response_model=list[ImportBatchRead])
def list_imports(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[ImportBatchRead]:
    return ImportService(session).list_batches(user.id)


@router.post("/imports/csv", response_model=ImportBatchRead)
async def upload_csv(
    account_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportBatchRead:
    payload = await file.read()
    try:
        return ImportService(session).upload_csv(
            user,
            account_id=account_id,
            filename=file.filename or "upload.csv",
            content_type=file.content_type or "text/csv",
            payload=payload,
        )
    except ImportError as error:
        _raise(error)
        raise


@router.post("/imports/pdf", response_model=ImportPreviewRead)
async def upload_pdf(
    account_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportPreviewRead:
    payload = await file.read()
    try:
        batch, rows = ImportService(session).upload_pdf(
            user,
            account_id=account_id,
            filename=file.filename or "upload.pdf",
            content_type=file.content_type or "application/pdf",
            payload=payload,
        )
    except ImportError as error:
        _raise(error)
        raise
    return ImportPreviewRead(batch=batch, rows=rows)


@router.get("/imports/{batch_id}", response_model=ImportBatchRead)
def get_import(
    batch_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportBatchRead:
    batch = ImportService(session).get_batch(user.id, batch_id)
    if batch is None:
        raise HTTPException(status_code=404, detail="Import not found")
    return batch


@router.post("/imports/{batch_id}/mapping", response_model=ImportPreviewRead)
def apply_mapping(
    batch_id: uuid.UUID,
    mapping: CsvMapping,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportPreviewRead:
    try:
        batch, rows = ImportService(session).apply_mapping(user, batch_id, mapping)
    except ImportError as error:
        _raise(error)
        raise
    return ImportPreviewRead(batch=batch, rows=rows)


@router.get("/imports/{batch_id}/rows", response_model=ImportPreviewRead)
def list_rows(
    batch_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportPreviewRead:
    preview = ImportService(session).get_preview(user.id, batch_id)
    if preview is None:
        raise HTTPException(status_code=404, detail="Import not found")
    batch, rows = preview
    return ImportPreviewRead(batch=batch, rows=rows)


@router.patch("/imports/{batch_id}/rows/{row_id}", response_model=ImportRowRead)
def update_row(
    batch_id: uuid.UUID,
    row_id: uuid.UUID,
    update: ImportRowUpdate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportRowRead:
    try:
        return ImportService(session).update_row(user, batch_id, row_id, update)
    except ImportError as error:
        _raise(error)
        raise


@router.post("/imports/{batch_id}/commit", response_model=ImportCommitRead)
def commit_import(
    batch_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> ImportCommitRead:
    try:
        batch, transaction_ids = ImportService(session).commit(user, batch_id)
    except ImportError as error:
        _raise(error)
        raise
    return ImportCommitRead(
        batch=batch,
        imported_count=batch.imported_count,
        skipped_duplicate_count=batch.skipped_duplicate_count,
        transaction_ids=transaction_ids,
    )
