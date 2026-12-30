import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.import_row import ImportRow


class ImportRowRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_for_batch(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> list[ImportRow]:
        statement = (
            select(ImportRow)
            .where(ImportRow.user_id == user_id, ImportRow.import_batch_id == batch_id)
            .order_by(ImportRow.source_row_number.asc(), ImportRow.id.asc())
        )
        return list(self._session.scalars(statement))

    def get_for_user(self, user_id: uuid.UUID, row_id: uuid.UUID) -> ImportRow | None:
        statement = select(ImportRow).where(ImportRow.user_id == user_id, ImportRow.id == row_id)
        return self._session.scalar(statement)

    def add(self, row: ImportRow) -> ImportRow:
        self._session.add(row)
        self._session.flush()
        return row

    def delete_for_batch(self, user_id: uuid.UUID, batch_id: uuid.UUID) -> None:
        self._session.execute(
            delete(ImportRow).where(
                ImportRow.user_id == user_id, ImportRow.import_batch_id == batch_id
            )
        )
        self._session.flush()
