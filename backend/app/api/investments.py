from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.investment import (
    ActivityIn,
    ActivityOut,
    AllocationOut,
    AllocationTargetsIn,
    HoldingIn,
    HoldingOut,
    HoldingsOut,
    HoldingUpdate,
    InvestmentsPreview,
    MoverMode,
    MoversOut,
    SummaryOut,
    SyncOut,
    Timeframe,
)
from app.services import investment_service

router = APIRouter(prefix="/api/investments", tags=["investments"])

DbSession = Annotated[Session, Depends(get_db)]

AssetTypeFilter = Literal["all", "stock", "etf", "bond", "cash"]


@router.get("/preview", response_model=InvestmentsPreview)
def investments_preview(db: DbSession) -> InvestmentsPreview:
    """Read-only movers + watchlist preview for the Dashboard mini-card."""
    return investment_service.preview(db)


@router.get("/summary", response_model=SummaryOut)
def investments_summary(
    db: DbSession,
    timeframe: Annotated[Timeframe, Query()] = "YTD",
) -> SummaryOut:
    """Portfolio totals, returns and the portfolio vs. S&P 500 curve (§4.3)."""
    return investment_service.summary(db, timeframe)


@router.get("/allocation", response_model=AllocationOut)
def investments_allocation(db: DbSession) -> AllocationOut:
    """Current vs. target weight for each asset class."""
    return investment_service.allocation(db)


@router.put("/allocation/targets", response_model=AllocationOut)
def set_allocation_targets(body: AllocationTargetsIn, db: DbSession) -> AllocationOut:
    """Persist the target weights and return the refreshed allocation."""
    return investment_service.set_allocation_targets(db, body)


@router.get("/holdings", response_model=HoldingsOut)
def list_holdings(
    db: DbSession,
    asset_type: Annotated[AssetTypeFilter, Query()] = "all",
) -> HoldingsOut:
    """Every position, optionally filtered by asset type."""
    return investment_service.list_holdings(db, asset_type)


@router.post(
    "/holdings", response_model=HoldingOut, status_code=status.HTTP_201_CREATED
)
def create_holding(body: HoldingIn, db: DbSession) -> HoldingOut:
    return investment_service.create_holding(db, body)


@router.put("/holdings/{holding_id}", response_model=HoldingOut)
def update_holding(holding_id: int, body: HoldingUpdate, db: DbSession) -> HoldingOut:
    return investment_service.update_holding(db, holding_id, body)


@router.delete("/holdings/{holding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_holding(holding_id: int, db: DbSession) -> Response:
    investment_service.delete_holding(db, holding_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/activity", response_model=list[ActivityOut])
def list_activity(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> list[ActivityOut]:
    """The Recent Investment Activity stream, newest first."""
    return investment_service.list_activity(db, limit)


@router.post(
    "/activity", response_model=ActivityOut, status_code=status.HTTP_201_CREATED
)
def log_activity(body: ActivityIn, db: DbSession) -> ActivityOut:
    """Log a trade and fold it into the position's shares / weighted cost basis."""
    return investment_service.log_activity(db, body)


@router.get("/movers", response_model=MoversOut)
def investments_movers(
    db: DbSession,
    mode: Annotated[MoverMode, Query()] = "movers",
) -> MoversOut:
    """Top movers (by absolute day change) or the watchlist, with sparklines."""
    return investment_service.movers(db, mode)


@router.post("/sync", response_model=SyncOut)
def sync_investments(
    db: DbSession,
    force: Annotated[bool, Query()] = False,
) -> SyncOut:
    """Refresh live quotes and the benchmark; TTL-debounced unless forced."""
    return investment_service.sync(db, force)


@router.get("/export")
def export_holdings(db: DbSession) -> Response:
    """CSV of every position, most valuable first."""
    csv_body = investment_service.export_csv(db)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="investments.csv"'},
    )
