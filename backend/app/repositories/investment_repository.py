import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AssetAllocationTarget,
    Holding,
    InvestmentTransaction,
    PriceSnapshot,
)


def list_holdings(db: Session) -> list[Holding]:
    """Every holding and watchlist entry, ordered by ticker."""
    return list(db.scalars(select(Holding).order_by(Holding.ticker)))


def get_holding(db: Session, holding_id: int) -> Holding | None:
    return db.get(Holding, holding_id)


def find_holding(db: Session, ticker: str) -> Holding | None:
    stmt = select(Holding).where(Holding.ticker == ticker).order_by(Holding.id)
    return db.scalars(stmt).first()


def add_holding(db: Session, holding: Holding) -> Holding:
    db.add(holding)
    db.flush()
    return holding


def delete_holding(db: Session, holding: Holding) -> None:
    db.delete(holding)
    db.flush()


def list_activity(db: Session, limit: int) -> list[InvestmentTransaction]:
    """Recent investment activity, newest first."""
    stmt = (
        select(InvestmentTransaction)
        .order_by(
            InvestmentTransaction.executed_at.desc(), InvestmentTransaction.id.desc()
        )
        .limit(limit)
    )
    return list(db.scalars(stmt))


def add_activity(db: Session, txn: InvestmentTransaction) -> InvestmentTransaction:
    db.add(txn)
    db.flush()
    return txn


def price_series(db: Session, symbol: str, limit: int) -> list[int]:
    """The most recent `limit` closes for a symbol, oldest first."""
    stmt = (
        select(PriceSnapshot.close_cents)
        .where(PriceSnapshot.symbol == symbol)
        .order_by(PriceSnapshot.snapshot_date.desc())
        .limit(limit)
    )
    return [int(close) for close in db.scalars(stmt)][::-1]


def snapshots_in_range(
    db: Session, symbols: list[str], start: dt.date | None, end: dt.date | None
) -> list[PriceSnapshot]:
    """Snapshots for the given symbols inside [start, end], oldest first."""
    if not symbols:
        return []
    stmt = select(PriceSnapshot).where(PriceSnapshot.symbol.in_(symbols))
    if start is not None:
        stmt = stmt.where(PriceSnapshot.snapshot_date >= start)
    if end is not None:
        stmt = stmt.where(PriceSnapshot.snapshot_date <= end)
    stmt = stmt.order_by(PriceSnapshot.snapshot_date)
    return list(db.scalars(stmt))


def earliest_snapshot_date(db: Session) -> dt.date | None:
    return db.scalar(
        select(PriceSnapshot.snapshot_date).order_by(PriceSnapshot.snapshot_date)
    )


def latest_snapshot_date(db: Session) -> dt.date | None:
    stmt = select(PriceSnapshot.snapshot_date).order_by(
        PriceSnapshot.snapshot_date.desc()
    )
    return db.scalar(stmt)


def upsert_snapshot(
    db: Session, symbol: str, snapshot_date: dt.date, close_cents: int
) -> None:
    """Insert the close for (symbol, date) or overwrite it when it exists."""
    stmt = select(PriceSnapshot).where(
        PriceSnapshot.symbol == symbol, PriceSnapshot.snapshot_date == snapshot_date
    )
    existing = db.scalars(stmt).first()
    if existing is None:
        db.add(
            PriceSnapshot(
                symbol=symbol, snapshot_date=snapshot_date, close_cents=close_cents
            )
        )
    else:
        existing.close_cents = close_cents
    db.flush()


def list_targets(db: Session) -> list[AssetAllocationTarget]:
    return list(
        db.scalars(select(AssetAllocationTarget).order_by(AssetAllocationTarget.id))
    )


def get_target(db: Session, asset_class: str) -> AssetAllocationTarget | None:
    stmt = select(AssetAllocationTarget).where(
        AssetAllocationTarget.asset_class == asset_class
    )
    return db.scalars(stmt).first()
