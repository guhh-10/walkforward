"""Investments domain: summary, allocation, holdings, activity, movers, export.

Prices are integer cents everywhere in the database; this layer converts to
major units at the boundary so the API speaks dollars (or rupiah) directly.
"""

import csv
import datetime as dt
import io
from collections.abc import Sequence
from typing import cast

from sqlalchemy.orm import Session

from app.models import AssetAllocationTarget, Holding, InvestmentTransaction
from app.repositories import account_repository, investment_repository
from app.schemas.investment import (
    ALLOCATION_CLASSES,
    ActivityIn,
    ActivityOut,
    AllocationOut,
    AllocationSlice,
    AllocationTargetsIn,
    AssetType,
    HoldingIn,
    HoldingOut,
    HoldingPreview,
    HoldingsOut,
    HoldingUpdate,
    InvestmentsPreview,
    MoverMode,
    MoverOut,
    MoversOut,
    SummaryOut,
    SyncOut,
    SyncSource,
    Timeframe,
)
from app.services import market_data_service
from app.services.errors import NotFoundError, ValidationDomainError
from app.services.transaction_service import to_cents

_SPARKLINE_POINTS = 10
_MAX_ITEMS = 6
_TARGET_SUM_EPSILON = 0.01

_TIMEFRAME_DAYS: dict[str, int] = {"1D": 1, "1W": 7, "1M": 30, "3M": 90, "1Y": 365}


def _change_pct(holding: Holding) -> float | None:
    if holding.prev_close_cents <= 0:
        return None
    diff = holding.current_price_cents - holding.prev_close_cents
    return round(diff / holding.prev_close_cents * 100, 2)


def _holdings(db: Session) -> list[Holding]:
    return investment_repository.list_holdings(db)


def _positions(db: Session) -> list[Holding]:
    """Real positions only; watchlist entries are excluded from the totals."""
    return [h for h in _holdings(db) if not h.is_watchlist]


def _value_cents(holding: Holding) -> int:
    return round(holding.shares * holding.current_price_cents)


# --------------------------------------------------------------------------- #
# Preview (Dashboard mini-card)
# --------------------------------------------------------------------------- #
def _to_preview(db: Session, holding: Holding) -> HoldingPreview:
    closes = investment_repository.price_series(db, holding.ticker, _SPARKLINE_POINTS)
    return HoldingPreview(
        ticker=holding.ticker,
        name=holding.name,
        asset_type=cast(AssetType, holding.asset_type),
        price=holding.current_price_cents / 100,
        change_pct=_change_pct(holding),
        sparkline=[cents / 100 for cents in closes],
    )


def preview(db: Session) -> InvestmentsPreview:
    """The Dashboard's movers + watchlist mini-card."""
    holdings = _holdings(db)
    positions = [h for h in holdings if not h.is_watchlist]
    total_cents = sum(h.shares * h.current_price_cents for h in positions)
    movers = sorted(positions, key=lambda h: abs(_change_pct(h) or 0.0), reverse=True)[
        :_MAX_ITEMS
    ]
    watchlist = [h for h in holdings if h.is_watchlist][:_MAX_ITEMS]
    return InvestmentsPreview(
        total_portfolio_value=round(total_cents / 100, 2),
        movers=[_to_preview(db, h) for h in movers],
        watchlist=[_to_preview(db, h) for h in watchlist],
    )


# --------------------------------------------------------------------------- #
# Summary: totals, returns and the portfolio vs. S&P 500 curve
# --------------------------------------------------------------------------- #
def _start_date(timeframe: Timeframe, end: dt.date) -> dt.date | None:
    if timeframe == "ALL":
        return None
    if timeframe == "YTD":
        return dt.date(end.year, 1, 1)
    return end - dt.timedelta(days=_TIMEFRAME_DAYS[timeframe])


def _close_lookup(
    snapshots, symbols: Sequence[str]
) -> dict[str, list[tuple[dt.date, int]]]:
    lookup: dict[str, list[tuple[dt.date, int]]] = {symbol: [] for symbol in symbols}
    for snap in snapshots:
        if snap.symbol in lookup:
            lookup[snap.symbol].append((snap.snapshot_date, snap.close_cents))
    return lookup


def _close_on(rows: list[tuple[dt.date, int]], day: dt.date) -> int | None:
    """The most recent close on or before `day` (carry-forward), else None."""
    found: int | None = None
    for when, close in rows:
        if when > day:
            break
        found = close
    return found


def _series(
    db: Session, positions: Sequence[Holding], start: dt.date | None, end: dt.date
) -> tuple[list[tuple[dt.date, float, float]], float | None]:
    """Portfolio value per date with the benchmark rebased to the same start."""
    symbols = sorted(
        {h.ticker for h in positions} | {market_data_service.BENCHMARK_SYMBOL}
    )
    snapshots = investment_repository.snapshots_in_range(db, symbols, None, end)
    lookup = _close_lookup(snapshots, symbols)

    dates = sorted(
        {
            snap.snapshot_date
            for snap in snapshots
            if start is None or snap.snapshot_date >= start
        }
    )

    points: list[tuple[dt.date, float, float]] = []
    bench_rows = lookup.get(market_data_service.BENCHMARK_SYMBOL, [])
    bench_start: int | None = None
    port_start: float | None = None
    for day in dates:
        value = 0.0
        for holding in positions:
            close = _close_on(lookup.get(holding.ticker, []), day)
            if close is not None:
                value += holding.shares * close / 100
        bench_close = _close_on(bench_rows, day)
        if bench_start is None and bench_close is not None and value > 0:
            bench_start, port_start = bench_close, value
        benchmark = (
            port_start * bench_close / bench_start
            if bench_start and port_start and bench_close is not None
            else 0.0
        )
        points.append((day, round(value, 2), round(benchmark, 2)))

    return points, port_start


def _sync_source(db: Session, today: dt.date) -> SyncSource:
    """Live when a snapshot landed today (or yesterday), else the cached cache."""
    latest = investment_repository.latest_snapshot_date(db)
    if latest is not None and (today - latest).days <= 1:
        return "live"
    return "cache"


def summary(db: Session, timeframe: Timeframe) -> SummaryOut:
    positions = _positions(db)
    total_cents = sum(_value_cents(h) for h in positions)
    invested_cents = sum(round(h.shares * h.avg_cost_cents) for h in positions)
    cash_cents = sum(_value_cents(h) for h in positions if h.asset_class == "cash")
    gains_cents = total_cents - invested_cents
    gains_pct = round(gains_cents / invested_cents * 100, 2) if invested_cents else None

    today = dt.date.today()
    end = investment_repository.latest_snapshot_date(db) or today
    start = _start_date(timeframe, end)
    points, _ = _series(db, positions, start, end)

    if points:
        first_port, last_port = points[0][1], points[-1][1]
        period_return = round(last_port - first_port, 2)
        period_return_pct = (
            round(period_return / first_port * 100, 2) if first_port else None
        )
        bench_first = points[0][2]
        bench_last = points[-1][2]
        benchmark_return_pct = (
            round((bench_last / bench_first - 1) * 100, 2) if bench_first else None
        )
    else:
        period_return = 0.0
        period_return_pct = None
        benchmark_return_pct = None

    updated_at = max((h.updated_at for h in positions), default=None)
    return SummaryOut(
        timeframe=timeframe,
        total_portfolio_value=round(total_cents / 100, 2),
        total_invested=round(invested_cents / 100, 2),
        cash_balance=round(cash_cents / 100, 2),
        unrealized_gains=round(gains_cents / 100, 2),
        unrealized_gains_pct=gains_pct,
        period_return=period_return,
        period_return_pct=period_return_pct,
        benchmark_return_pct=benchmark_return_pct,
        updated_at=updated_at,
        source=_sync_source(db, today),
        series=[
            {"date": day.isoformat(), "portfolio": port, "benchmark": bench}
            for day, port, bench in points
        ],
    )


# --------------------------------------------------------------------------- #
# Allocation
# --------------------------------------------------------------------------- #
def allocation(db: Session) -> AllocationOut:
    positions = _positions(db)
    total_cents = sum(_value_cents(h) for h in positions)
    targets = {
        t.asset_class: t.target_pct for t in investment_repository.list_targets(db)
    }
    totals: dict[str, int] = {cls: 0 for cls in ALLOCATION_CLASSES}
    for holding in positions:
        totals[holding.asset_class] += _value_cents(holding)

    slices = [
        AllocationSlice(
            asset_class=cls,
            value=round(totals[cls] / 100, 2),
            pct=round(totals[cls] / total_cents * 100, 2) if total_cents else 0.0,
            target_pct=round(targets.get(cls, 0.0), 2),
        )
        for cls in ALLOCATION_CLASSES
    ]
    return AllocationOut(slices=slices, total_value=round(total_cents / 100, 2))


def set_allocation_targets(db: Session, data: AllocationTargetsIn) -> AllocationOut:
    """Upsert each class's target weight; the four together may not exceed 100%."""
    total = sum(item.target_pct for item in data.targets)
    if total > 100 + _TARGET_SUM_EPSILON:
        raise ValidationDomainError(
            "TARGETS_EXCEED_100",
            f"Allocation targets sum to {total:.2f}%, which exceeds 100%.",
        )
    for item in data.targets:
        existing = investment_repository.get_target(db, item.asset_class)
        if existing is None:
            db.add(
                AssetAllocationTarget(
                    asset_class=item.asset_class, target_pct=item.target_pct
                )
            )
        else:
            existing.target_pct = item.target_pct
    db.commit()
    return allocation(db)


# --------------------------------------------------------------------------- #
# Holdings CRUD
# --------------------------------------------------------------------------- #
def _load_holding(db: Session, holding_id: int) -> Holding:
    holding = investment_repository.get_holding(db, holding_id)
    if holding is None:
        raise NotFoundError("HOLDING_NOT_FOUND", f"Holding {holding_id} not found.")
    return holding


def _validate_account(db: Session, account_id: int | None) -> None:
    if account_id is not None and account_repository.get_by_id(db, account_id) is None:
        raise ValidationDomainError(
            "ACCOUNT_NOT_FOUND", f"Account {account_id} does not exist."
        )


def list_holdings(db: Session, asset_type: str = "all") -> HoldingsOut:
    positions = _positions(db)
    if asset_type != "all":
        positions = [h for h in positions if h.asset_type == asset_type]
    items = [HoldingOut.from_model(h) for h in positions]
    return HoldingsOut(
        items=items,
        total_count=len(items),
        total_value=round(sum(item.total_value for item in items), 2),
    )


def create_holding(db: Session, data: HoldingIn) -> HoldingOut:
    _validate_account(db, data.account_id)
    holding = Holding(
        ticker=data.ticker.upper(),
        name=data.name,
        asset_type=data.asset_type,
        asset_class=data.asset_class,
        shares=data.shares,
        avg_cost_cents=to_cents(data.avg_cost),
        current_price_cents=to_cents(data.current_price),
        account_id=data.account_id,
        is_watchlist=data.is_watchlist,
    )
    investment_repository.add_holding(db, holding)
    db.commit()
    db.refresh(holding)
    return HoldingOut.from_model(holding)


def update_holding(db: Session, holding_id: int, data: HoldingUpdate) -> HoldingOut:
    holding = _load_holding(db, holding_id)
    if data.name is not None:
        holding.name = data.name
    if data.asset_type is not None:
        holding.asset_type = data.asset_type
    if data.asset_class is not None:
        holding.asset_class = data.asset_class
    if data.shares is not None:
        holding.shares = data.shares
    if data.avg_cost is not None:
        holding.avg_cost_cents = to_cents(data.avg_cost)
    if data.current_price is not None:
        holding.current_price_cents = to_cents(data.current_price)
    if data.account_id is not None:
        _validate_account(db, data.account_id)
        holding.account_id = data.account_id
    if data.is_watchlist is not None:
        holding.is_watchlist = data.is_watchlist
    db.commit()
    db.refresh(holding)
    return HoldingOut.from_model(holding)


def delete_holding(db: Session, holding_id: int) -> None:
    holding = _load_holding(db, holding_id)
    investment_repository.delete_holding(db, holding)
    db.commit()


# --------------------------------------------------------------------------- #
# Movers & watchlist
# --------------------------------------------------------------------------- #
def _mover(db: Session, holding: Holding) -> MoverOut:
    closes = investment_repository.price_series(db, holding.ticker, _SPARKLINE_POINTS)
    return MoverOut(
        id=holding.id,
        ticker=holding.ticker,
        name=holding.name,
        price=holding.current_price_cents / 100,
        change_pct=_change_pct(holding),
        sparkline=[cents / 100 for cents in closes],
    )


def movers(db: Session, mode: MoverMode) -> MoversOut:
    holdings = _holdings(db)
    if mode == "watchlist":
        chosen = [h for h in holdings if h.is_watchlist]
    else:
        chosen = [h for h in holdings if not h.is_watchlist]
        chosen.sort(key=lambda h: abs(_change_pct(h) or 0.0), reverse=True)
    return MoversOut(mode=mode, items=[_mover(db, h) for h in chosen[:_MAX_ITEMS]])


# --------------------------------------------------------------------------- #
# Activity
# --------------------------------------------------------------------------- #
def _apply_activity(db: Session, txn: InvestmentTransaction) -> None:
    """Fold a buy/sell/DRIP into the position, keeping a weighted avg cost."""
    if txn.ticker is None or txn.action not in ("BUY", "SELL", "DRIP"):
        return
    holding = investment_repository.find_holding(db, txn.ticker)
    if holding is None:
        raise ValidationDomainError(
            "HOLDING_NOT_FOUND", f"No holding for ticker {txn.ticker}."
        )
    if txn.action == "SELL":
        holding.shares = max(holding.shares - txn.shares, 0.0)
        return
    new_shares = holding.shares + txn.shares
    if new_shares > 0:
        cost = holding.shares * holding.avg_cost_cents + txn.shares * txn.price_cents
        holding.avg_cost_cents = round(cost / new_shares)
    holding.shares = new_shares


def log_activity(db: Session, data: ActivityIn) -> ActivityOut:
    _validate_account(db, data.account_id)
    ticker = data.ticker.upper() if data.ticker else None
    total_cents = (
        to_cents(data.total) if data.total else round(data.shares * data.price * 100)
    )
    txn = InvestmentTransaction(
        account_id=data.account_id,
        ticker=ticker,
        action=data.action,
        shares=data.shares,
        price_cents=to_cents(data.price),
        total_cents=total_cents,
        label=data.label,
        status=data.status,
        executed_at=data.executed_at or dt.datetime.now(dt.UTC).replace(tzinfo=None),
    )
    investment_repository.add_activity(db, txn)
    _apply_activity(db, txn)
    db.commit()
    db.refresh(txn)
    return ActivityOut.from_model(txn)


def list_activity(db: Session, limit: int = 10) -> list[ActivityOut]:
    return [
        ActivityOut.from_model(txn)
        for txn in investment_repository.list_activity(db, limit)
    ]


# --------------------------------------------------------------------------- #
# Sync & export
# --------------------------------------------------------------------------- #
def sync(db: Session, force: bool = False) -> SyncOut:
    """Refresh live quotes and the benchmark from `market_data_service`."""
    return market_data_service.sync(db, force=force)


_CSV_HEADER = [
    "Ticker",
    "Name",
    "Asset Type",
    "Asset Class",
    "Shares",
    "Avg Cost",
    "Current Price",
    "Total Value",
    "Return Amount",
    "Return %",
]


def export_csv(db: Session) -> str:
    """RFC-4180 CSV of every position, most valuable first."""
    items = sorted(
        (HoldingOut.from_model(h) for h in _positions(db)),
        key=lambda item: item.total_value,
        reverse=True,
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(_CSV_HEADER)
    for item in items:
        writer.writerow(
            [
                item.ticker,
                item.name,
                item.asset_type,
                item.asset_class,
                f"{item.shares:g}",
                f"{item.avg_cost:.2f}",
                f"{item.current_price:.2f}",
                f"{item.total_value:.2f}",
                f"{item.return_amount:.2f}",
                f"{item.return_pct:.2f}" if item.return_pct is not None else "",
            ]
        )
    return buffer.getvalue()
