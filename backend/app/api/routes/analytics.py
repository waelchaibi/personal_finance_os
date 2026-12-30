import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.analytics import (
    AccountsAnalyticsRead,
    CategoryBreakdownRead,
    InsightsRead,
    MonthlySeriesRead,
    OverviewRead,
)
from app.services.analytics.service import AnalyticsError, AnalyticsService

router = APIRouter(tags=["analytics"])


def _raise(error: AnalyticsError) -> None:
    raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def _params(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    account_id: uuid.UUID | None = Query(default=None),
    include_pending: bool = Query(default=False),
) -> dict[str, object]:
    return {
        "date_from": date_from,
        "date_to": date_to,
        "account_id": account_id,
        "include_pending": include_pending,
    }


@router.get("/analytics/overview", response_model=OverviewRead)
def analytics_overview(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    params: dict[str, object] = Depends(_params),
) -> OverviewRead:
    try:
        return AnalyticsService(session).overview(user.id, **params)  # type: ignore[arg-type]
    except AnalyticsError as error:
        _raise(error)
        raise


@router.get("/analytics/monthly", response_model=MonthlySeriesRead)
def analytics_monthly(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    params: dict[str, object] = Depends(_params),
) -> MonthlySeriesRead:
    try:
        return AnalyticsService(session).monthly(user.id, **params)  # type: ignore[arg-type]
    except AnalyticsError as error:
        _raise(error)
        raise


@router.get("/analytics/categories", response_model=CategoryBreakdownRead)
def analytics_categories(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    params: dict[str, object] = Depends(_params),
) -> CategoryBreakdownRead:
    try:
        return AnalyticsService(session).categories(user.id, **params)  # type: ignore[arg-type]
    except AnalyticsError as error:
        _raise(error)
        raise


@router.get("/analytics/accounts", response_model=AccountsAnalyticsRead)
def analytics_accounts(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    params: dict[str, object] = Depends(_params),
) -> AccountsAnalyticsRead:
    try:
        return AnalyticsService(session).accounts(user.id, **params)  # type: ignore[arg-type]
    except AnalyticsError as error:
        _raise(error)
        raise


@router.get("/analytics/insights", response_model=InsightsRead)
def analytics_insights(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    params: dict[str, object] = Depends(_params),
) -> InsightsRead:
    try:
        return AnalyticsService(session).insights(user.id, **params)  # type: ignore[arg-type]
    except AnalyticsError as error:
        _raise(error)
        raise
