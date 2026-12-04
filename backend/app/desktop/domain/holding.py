"""A single portfolio holding (a position in one ticker)."""

from __future__ import annotations

from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import ValidationError
from app.desktop.domain.money import Money


class Holding(FinancialEntity):
    """A position of ``shares`` in a ticker valued at the current price."""

    def __init__(
        self,
        ticker: str,
        name: str,
        shares: float,
        avg_cost: Money,
        price: Money,
        entity_id: int | None = None,
        asset_type: str = "stock",
        asset_class: str = "us_equities",
    ) -> None:
        super().__init__(name, entity_id)
        self._ticker = ticker.upper()
        self._shares = shares
        self._avg_cost = avg_cost
        self._price = price
        self._asset_type = asset_type
        self._asset_class = asset_class

    @property
    def ticker(self) -> str:
        return self._ticker

    @property
    def shares(self) -> float:
        return self._shares

    @property
    def price(self) -> Money:
        return self._price

    @property
    def avg_cost(self) -> Money:
        return self._avg_cost

    @property
    def asset_type(self) -> str:
        return self._asset_type

    @property
    def asset_class(self) -> str:
        return self._asset_class

    def market_value(self) -> Money:
        return self._price * self._shares

    def cost_basis(self) -> Money:
        return self._avg_cost * self._shares

    def unrealized_gain(self) -> Money:
        return self.market_value() - self.cost_basis()

    def gain_pct(self) -> float:
        basis = self.cost_basis()
        if basis.cents == 0:
            return 0.0
        return round(self.unrealized_gain().cents / basis.cents * 100, 2)

    @property
    def kind(self) -> str:
        return "Holding"

    def summary_line(self) -> str:
        return (
            f"{self._ticker} · {self._shares:g} sh · "
            f"{self.market_value()} ({self.gain_pct():+.2f}%)"
        )

    def validate(self) -> None:
        if not self._ticker.strip():
            raise ValidationError("Holding ticker must not be empty.")
        if self._shares < 0:
            raise ValidationError("Holding shares must not be negative.")
