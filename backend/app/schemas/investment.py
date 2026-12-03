import datetime as dt
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.models.holding import Holding, InvestmentTransaction

AssetType = Literal["stock", "etf", "bond", "cash"]
AssetClass = Literal["us_equities", "intl_equities", "fixed_income", "cash"]
Timeframe = Literal["1D", "1W", "1M", "3M", "YTD", "1Y", "ALL"]
MoverMode = Literal["movers", "watchlist"]
SyncSource = Literal["live", "cache"]
InvestmentAction = Literal["BUY", "SELL", "DRIP", "DEPOSIT", "WITHDRAWAL"]

ALLOCATION_CLASSES: tuple[AssetClass, ...] = (
    "us_equities",
    "intl_equities",
    "fixed_income",
    "cash",
)


class HoldingPreview(BaseModel):
    """A position or watchlist entry as shown on the Dashboard mini-card."""

    ticker: str
    name: str
    asset_type: AssetType
    price: float
    change_pct: float | None  # vs. previous close; null when there is no prior close
    sparkline: list[float]  # recent closes, oldest first


class InvestmentsPreview(BaseModel):
    total_portfolio_value: float
    movers: list[HoldingPreview]
    watchlist: list[HoldingPreview]


def _change_pct(holding: "Holding") -> float | None:
    """Day change vs. the previous close; null when there is no prior close."""
    if holding.prev_close_cents <= 0:
        return None
    diff = holding.current_price_cents - holding.prev_close_cents
    return round(diff / holding.prev_close_cents * 100, 2)


class HoldingOut(BaseModel):
    """A holding or watchlist entry with its cost-basis and return numbers."""

    id: int
    account_id: int | None
    ticker: str
    name: str
    asset_type: AssetType
    asset_class: AssetClass
    shares: float
    avg_cost: float
    current_price: float
    total_value: float
    cost_basis: float
    return_amount: float
    return_pct: float | None  # null when the cost basis is zero
    change_pct: float | None
    is_watchlist: bool
    updated_at: dt.datetime

    @classmethod
    def from_model(cls, holding: "Holding") -> "HoldingOut":
        total_cents = round(holding.shares * holding.current_price_cents)
        cost_cents = round(holding.shares * holding.avg_cost_cents)
        gain_cents = total_cents - cost_cents
        return_pct = round(gain_cents / cost_cents * 100, 2) if cost_cents else None
        return cls(
            id=holding.id,
            account_id=holding.account_id,
            ticker=holding.ticker,
            name=holding.name,
            asset_type=cast(AssetType, holding.asset_type),
            asset_class=cast(AssetClass, holding.asset_class),
            shares=round(holding.shares, 6),
            avg_cost=holding.avg_cost_cents / 100,
            current_price=holding.current_price_cents / 100,
            total_value=total_cents / 100,
            cost_basis=cost_cents / 100,
            return_amount=gain_cents / 100,
            return_pct=return_pct,
            change_pct=_change_pct(holding),
            is_watchlist=holding.is_watchlist,
            updated_at=holding.updated_at,
        )


class HoldingsOut(BaseModel):
    items: list[HoldingOut]
    total_count: int
    total_value: float


class HoldingIn(BaseModel):
    """Create payload for a holding (amounts in major units)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    ticker: str = Field(min_length=1, max_length=12)
    name: str = Field(min_length=1, max_length=120)
    asset_type: AssetType
    asset_class: AssetClass
    shares: float = Field(default=0, ge=0)
    avg_cost: float = Field(default=0, ge=0)
    current_price: float = Field(default=0, ge=0)
    account_id: int | None = None
    is_watchlist: bool = False


class HoldingUpdate(BaseModel):
    """Partial update; only the provided fields are changed."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    asset_type: AssetType | None = None
    asset_class: AssetClass | None = None
    shares: float | None = Field(default=None, ge=0)
    avg_cost: float | None = Field(default=None, ge=0)
    current_price: float | None = Field(default=None, ge=0)
    account_id: int | None = None
    is_watchlist: bool | None = None


class AllocationSlice(BaseModel):
    asset_class: AssetClass
    value: float
    pct: float
    target_pct: float


class AllocationOut(BaseModel):
    slices: list[AllocationSlice]
    total_value: float


class AllocationTargetItem(BaseModel):
    asset_class: AssetClass
    target_pct: float = Field(ge=0, le=100)


class AllocationTargetsIn(BaseModel):
    targets: list[AllocationTargetItem]


class SeriesPoint(BaseModel):
    date: str  # YYYY-MM-DD
    portfolio: float
    benchmark: float


class SummaryOut(BaseModel):
    """The Investments hero: totals, returns and the portfolio vs. benchmark curve."""

    timeframe: Timeframe
    total_portfolio_value: float
    total_invested: float
    cash_balance: float
    unrealized_gains: float
    unrealized_gains_pct: float | None
    period_return: float
    period_return_pct: float | None
    benchmark_return_pct: float | None
    updated_at: dt.datetime | None
    source: SyncSource
    series: list[SeriesPoint]


class MoverOut(BaseModel):
    id: int
    ticker: str
    name: str
    price: float
    change_pct: float | None
    sparkline: list[float]


class MoversOut(BaseModel):
    mode: MoverMode
    items: list[MoverOut]


class ActivityOut(BaseModel):
    id: int
    account_id: int | None
    ticker: str | None
    action: InvestmentAction
    shares: float
    price: float
    total: float
    label: str | None
    status: str | None
    executed_at: dt.datetime

    @classmethod
    def from_model(cls, txn: "InvestmentTransaction") -> "ActivityOut":
        return cls(
            id=txn.id,
            account_id=txn.account_id,
            ticker=txn.ticker,
            action=cast(InvestmentAction, txn.action),
            shares=round(txn.shares, 6),
            price=txn.price_cents / 100,
            total=txn.total_cents / 100,
            label=txn.label,
            status=txn.status,
            executed_at=txn.executed_at,
        )


class ActivityIn(BaseModel):
    """A logged buy/sell/DRIP/deposit/withdrawal; folds into the position."""

    model_config = ConfigDict(str_strip_whitespace=True)

    action: InvestmentAction
    ticker: str | None = Field(default=None, max_length=12)
    shares: float = Field(default=0, ge=0)
    price: float = Field(default=0, ge=0)
    total: float = Field(default=0, ge=0)
    label: str | None = Field(default=None, max_length=60)
    status: str | None = Field(default=None, max_length=30)
    account_id: int | None = None
    executed_at: dt.datetime | None = None


class SyncOut(BaseModel):
    updated: int
    symbols: list[str]
    source: SyncSource
    updated_at: dt.datetime | None
