from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.category import CategoryRead
from app.services.ledger.service import LedgerService

router = APIRouter(tags=["categories"])


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[CategoryRead]:
    categories = LedgerService(session).list_categories(user.id)
    return [CategoryRead.model_validate(category) for category in categories]
