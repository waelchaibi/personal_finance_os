import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.category import Category


class CategoryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[Category]:
        statement = (
            select(Category).where(Category.user_id == user_id).order_by(Category.name.asc())
        )
        return list(self._session.scalars(statement))

    def get_by_name(self, user_id: uuid.UUID, name: str) -> Category | None:
        statement = select(Category).where(Category.user_id == user_id, Category.name == name)
        return self._session.scalar(statement)

    def get_for_user(self, user_id: uuid.UUID, category_id: uuid.UUID) -> Category | None:
        statement = select(Category).where(
            Category.user_id == user_id, Category.id == category_id
        )
        return self._session.scalar(statement)

    def add(self, category: Category) -> Category:
        self._session.add(category)
        self._session.flush()
        return category
