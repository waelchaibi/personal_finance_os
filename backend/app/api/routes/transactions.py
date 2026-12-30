import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.transaction import TransactionRead
from app.services.ledger.service import LedgerService

router = APIRouter(tags=["transactions"])


@router.get("/transactions", response_model=list[TransactionRead])
def list_transactions(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    account_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[TransactionRead]:
    rows = LedgerService(session).list_transactions(
        user.id, account_id=account_id, limit=limit, offset=offset
    )
    if rows is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return [TransactionRead.model_validate(row) for row in rows]
