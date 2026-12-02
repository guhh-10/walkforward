import datetime as dt
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.summary import (
    ActivityHeatmap,
    CashflowSeries,
    MonthlySummary,
    PeriodSummary,
    TrendPoint,
)
from app.services import summary_service

router = APIRouter(prefix="/api/summary", tags=["summary"])

DbSession = Annotated[Session, Depends(get_db)]

MONTH_PATTERN = r"^(19|20)\d{2}-(0[1-9]|1[0-2])$"


@router.get("/monthly", response_model=MonthlySummary)
def monthly_summary(
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
) -> MonthlySummary:
    """Income, expense, net, and per-category split; defaults to the current month."""
    if month is None:
        month = dt.date.today().strftime("%Y-%m")
    return summary_service.monthly_summary(db, month)


@router.get("/trends", response_model=list[TrendPoint])
def trends(
    db: DbSession,
    months: Annotated[int, Query(ge=1, le=60)] = 12,
) -> list[TrendPoint]:
    """The last N calendar months (oldest first), zero-filled."""
    return summary_service.trends(db, months, dt.date.today())


@router.get("/cashflow", response_model=CashflowSeries)
def cashflow(
    db: DbSession,
    range_key: Annotated[str, Query(alias="range")] = "30D",
    bucket: Annotated[Literal["day", "week"], Query()] = "day",
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
) -> CashflowSeries:
    """Money In/Out/Net per day or week over a range; powers flow charts."""
    return summary_service.cashflow(
        db, range_key, bucket, dt.date.today(), date_from, date_to
    )


@router.get("/period", response_model=PeriodSummary)
def period_summary(
    db: DbSession,
    range_key: Annotated[str, Query(alias="range")] = "30D",
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
) -> PeriodSummary:
    """Range KPIs (money in/out, left over, savings rate) with prior-period deltas."""
    return summary_service.period_summary(
        db, range_key, dt.date.today(), date_from, date_to
    )


@router.get("/activity-heatmap", response_model=ActivityHeatmap)
def activity_heatmap(
    db: DbSession,
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
) -> ActivityHeatmap:
    """Per-day inflow/outflow/event counts and 0..4 intensity; powers the heatmap."""
    return summary_service.activity_heatmap(db, date_from, date_to, dt.date.today())
