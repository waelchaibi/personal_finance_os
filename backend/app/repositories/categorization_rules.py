import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.categorization_rule import CategorizationRule


class CategorizationRuleRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_user(self, user_id: uuid.UUID) -> list[CategorizationRule]:
        statement = (
            select(CategorizationRule)
            .where(CategorizationRule.user_id == user_id)
            .order_by(CategorizationRule.priority.desc(), CategorizationRule.pattern.asc())
        )
        return list(self._session.scalars(statement))

    def get_for_user(
        self, user_id: uuid.UUID, rule_id: uuid.UUID
    ) -> CategorizationRule | None:
        statement = select(CategorizationRule).where(
            CategorizationRule.user_id == user_id, CategorizationRule.id == rule_id
        )
        return self._session.scalar(statement)

    def add(self, rule: CategorizationRule) -> CategorizationRule:
        self._session.add(rule)
        self._session.flush()
        return rule
