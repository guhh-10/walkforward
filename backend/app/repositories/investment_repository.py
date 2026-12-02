from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Holding, PriceSnapshot


def list_holdings(db: Session) -> list[Holding]:
    """Every holding and watchlist entry, ordered by ticker."""
    return list(db.scalars(select(Holding).order_by(Holding.ticker)))


def price_series(db: Session, symbol: str, limit: int) -> list[int]:
    """The most recent `limit` closes for a symbol, oldest first."""
    stmt = (
        select(PriceSnapshot.close_cents)
        .where(PriceSnapshot.symbol == symbol)
        .order_by(PriceSnapshot.snapshot_date.desc())
        .limit(limit)
    )
    return [int(close) for close in db.scalars(stmt)][::-1]
