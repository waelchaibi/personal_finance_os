import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.account import AccountRead
from app.schemas.transaction import TransactionRead
from app.services.accounts.service import AccountService
from app.services.ledger.service import LedgerService

router = APIRouter(tags=["accounts"])


@router.get("/accounts", response_model=list[AccountRead])
def list_accounts(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[AccountRead]:
    accounts = AccountService(session).list_accounts(user.id)
    return [AccountRead.model_validate(account) for account in accounts]


@router.get("/accounts/{account_id}", response_model=AccountRead)
def get_account(
    account_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AccountRead:
    account = AccountService(session).get_account(user.id, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return AccountRead.model_validate(account)


@router.get("/accounts/{account_id}/transactions", response_model=list[TransactionRead])
def list_account_transactions(
    account_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[TransactionRead]:
    rows = LedgerService(session).list_transactions(
        user.id, account_id=account_id, limit=limit, offset=offset
    )
    if rows is None:
        raise HTTPException(status_code=404, detail="Account not found")
    return [TransactionRead.model_validate(row) for row in rows]
