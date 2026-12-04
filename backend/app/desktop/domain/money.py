"""An immutable money value object.

``Money`` stores a whole number of cents and never exposes it for mutation,
which is the simplest possible demonstration of encapsulation: callers can only
observe the balance through :attr:`cents`, :attr:`major` or the arithmetic
operators, all of which return new instances.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

_CENTS = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Money:
    """A monetary amount in integer cents."""

    cents: int

    def __post_init__(self) -> None:
        if isinstance(self.cents, bool) or not isinstance(self.cents, int):
            raise TypeError("Money.cents must be an int")

    # ------------------------------------------------------------------ #
    # Constructors
    # ------------------------------------------------------------------ #
    @classmethod
    def from_major(cls, amount: Decimal | float | str) -> Money:
        """Build ``Money`` from major units (e.g. dollars), rounding half-up."""
        value = Decimal(str(amount)).quantize(_CENTS, rounding=ROUND_HALF_UP)
        return cls(int(value * 100))

    @classmethod
    def zero(cls) -> Money:
        return cls(0)

    # ------------------------------------------------------------------ #
    # Views
    # ------------------------------------------------------------------ #
    @property
    def major(self) -> Decimal:
        """The amount in major units, e.g. ``12.34``."""
        return (Decimal(self.cents) / 100).quantize(_CENTS)

    @property
    def is_zero(self) -> bool:
        return self.cents == 0

    def format(self, symbol: str = "$") -> str:
        """Render with thousands separators, e.g. ``$1,234.50``."""
        sign = "-" if self.cents < 0 else ""
        return f"{sign}{symbol}{abs(self.major):,.2f}"

    # ------------------------------------------------------------------ #
    # Arithmetic (all return new instances)
    # ------------------------------------------------------------------ #
    def __add__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented  # type: ignore[return-value]
        return Money(self.cents + other.cents)

    def __sub__(self, other: object) -> Money:
        if not isinstance(other, Money):
            return NotImplemented  # type: ignore[return-value]
        return Money(self.cents - other.cents)

    def __neg__(self) -> Money:
        return Money(-self.cents)

    def __mul__(self, factor: object) -> Money:
        if not isinstance(factor, (int, float, Decimal)):
            return NotImplemented  # type: ignore[return-value]
        scaled = Decimal(self.cents) * Decimal(str(factor))
        return Money(int(scaled.quantize(Decimal(1), rounding=ROUND_HALF_UP)))

    __rmul__ = __mul__

    def __lt__(self, other: Money) -> bool:
        return self.cents < other.cents

    def __le__(self, other: Money) -> bool:
        return self.cents <= other.cents

    def __gt__(self, other: Money) -> bool:
        return self.cents > other.cents

    def __ge__(self, other: Money) -> bool:
        return self.cents >= other.cents

    def __str__(self) -> str:
        return self.format()
