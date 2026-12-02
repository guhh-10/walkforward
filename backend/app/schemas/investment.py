from typing import Literal

from pydantic import BaseModel

AssetType = Literal["stock", "etf", "bond", "cash"]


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
