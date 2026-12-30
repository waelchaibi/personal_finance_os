from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_session
from app.models.user import User
from app.repositories.users import UserRepository


def get_current_user(session: Session = Depends(get_session)) -> User:
    settings = get_settings()
    user = UserRepository(session).get_by_email(settings.local_user_email)
    if user is None:
        raise HTTPException(
            status_code=503,
            detail="Local user is not seeded. Run python -m app.db.seed.",
        )
    return user
