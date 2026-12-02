from typing import cast

from sqlalchemy.orm import Session

from app.models import Holding
from app.repositories import investment_repository
from app.schemas.investment import AssetType, HoldingPreview, InvestmentsPreview

_SPARKLINE_POINTS = 10
_MAX_ITEMS = 5


def _change_pct(holding: Holding) -> float | None:
    if holding.prev_close_cents <= 0:
        return None
    diff = holding.current_price_cents - holding.prev_close_cents
    return round(diff / holding.prev_close_cents * 100, 2)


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
    """The Dashboard's movers + watchlist mini-card; live sync comes later."""
    holdings = investment_repository.list_holdings(db)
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
