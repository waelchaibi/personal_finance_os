from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.categorization import (
    CategorizationRuleCreate,
    CategorizationRuleRead,
    RecategorizeResult,
)
from app.schemas.description_repair import (
    DescriptionRepairApply,
    DescriptionRepairAuditRead,
    DescriptionRepairResult,
)
from app.services.categorization.service import CategorizationError, CategorizationService
from app.services.imports.description_repair import (
    DescriptionRepairError,
    DescriptionRepairService,
)

router = APIRouter(tags=["categorization"])


def _raise(error: CategorizationError) -> None:
    raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.get("/categorization/rules", response_model=list[CategorizationRuleRead])
def list_rules(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[CategorizationRuleRead]:
    rules = CategorizationService(session).list_rules(user.id)
    return [CategorizationRuleRead.model_validate(rule) for rule in rules]


@router.post("/categorization/rules", response_model=CategorizationRuleRead)
def create_rule(
    payload: CategorizationRuleCreate,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> CategorizationRuleRead:
    try:
        rule = CategorizationService(session).save_rule(
            user,
            category_id=payload.category_id,
            pattern=payload.pattern,
            match_field=payload.match_field,
            match_type=payload.match_type,
            priority=payload.priority,
        )
        session.commit()
        session.refresh(rule)
        return CategorizationRuleRead.model_validate(rule)
    except CategorizationError as error:
        _raise(error)
        raise


@router.get("/transactions/recategorize", response_model=RecategorizeResult)
def preview_recategorize(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> RecategorizeResult:
    payload = CategorizationService(session).recategorize_preview(user.id)
    return RecategorizeResult.model_validate(payload)


@router.post("/transactions/recategorize", response_model=RecategorizeResult)
def apply_recategorize(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> RecategorizeResult:
    payload = CategorizationService(session).recategorize_apply(user.id)
    return RecategorizeResult.model_validate(payload)


@router.get("/transactions/description-repair", response_model=DescriptionRepairResult)
def preview_description_repair(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DescriptionRepairResult:
    try:
        payload = DescriptionRepairService(session).preview(user.id)
    except DescriptionRepairError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return DescriptionRepairResult.model_validate(payload)


@router.post("/transactions/description-repair", response_model=DescriptionRepairResult)
def apply_description_repair(
    payload: DescriptionRepairApply,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> DescriptionRepairResult:
    try:
        result = DescriptionRepairService(session).apply(user, confirm=payload.confirm)
    except DescriptionRepairError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return DescriptionRepairResult.model_validate(result)


@router.get(
    "/transactions/description-repair/audits",
    response_model=list[DescriptionRepairAuditRead],
)
def list_description_repair_audits(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
) -> list[DescriptionRepairAuditRead]:
    rows = DescriptionRepairService(session).list_audits(user.id)
    return [DescriptionRepairAuditRead.model_validate(row) for row in rows]
