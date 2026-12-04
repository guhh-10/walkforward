"""Portfolio use-cases: manage holdings and their valuation."""

from __future__ import annotations

from app.desktop.domain.holding import Holding
from app.desktop.domain.money import Money
from app.desktop.repositories.base import Repository


class PortfolioService:
    """Add, list and value investment holdings."""

    def __init__(self, holdings: Repository[Holding]) -> None:
        self._holdings = holdings

    def list_holdings(self) -> list[Holding]:
        return self._holdings.list_all()

    def create_holding(
        self,
        *,
        ticker: str,
        name: str,
        shares: float,
        avg_cost: Money,
        price: Money,
        asset_type: str = "stock",
        asset_class: str = "us_equities",
    ) -> Holding:
        holding = Holding(
            ticker=ticker,
            name=name,
            shares=shares,
            avg_cost=avg_cost,
            price=price,
            asset_type=asset_type,
            asset_class=asset_class,
        )
        holding.validate()
        return self._holdings.add(holding)

    def delete_holding(self, holding_id: int) -> None:
        self._holdings.delete(holding_id)

    def total_value(self) -> Money:
        return sum((h.market_value() for h in self._holdings.list_all()), Money.zero())
