"""Account hierarchy: one abstract parent and four concrete subclasses.

The hierarchy is the inheritance requirement, and ``monthly_interest`` is the
polymorphic method: each subclass provides its own projection and the service
layer calls it without knowing which concrete type it holds.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal

from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import InsufficientFundsError, ValidationError
from app.desktop.domain.money import Money

# Common account type labels, also used to reconstruct the right subclass.
CHECKING = "checking"
SAVINGS = "savings"
CREDIT = "credit"
BROKERAGE = "brokerage"
ACCOUNT_TYPES = (CHECKING, SAVINGS, CREDIT, BROKERAGE)


class Account(FinancialEntity, ABC):
    """Abstract account; concrete subclasses model different product types."""

    def __init__(
        self,
        name: str,
        balance: Money,
        entity_id: int | None = None,
        institution: str | None = None,
        is_active: bool = True,
        apy_bps: float = 0.0,
    ) -> None:
        super().__init__(name, entity_id)
        self._balance = balance
        self._institution = institution
        self._is_active = is_active
        self._apy_bps = apy_bps

    # ------------------------------------------------------------------ #
    # State
    # ------------------------------------------------------------------ #
    @property
    def balance(self) -> Money:
        return self._balance

    @property
    def institution(self) -> str | None:
        return self._institution

    @property
    def is_active(self) -> bool:
        return self._is_active

    @property
    def apy_bps(self) -> float:
        return self._apy_bps

    # ------------------------------------------------------------------ #
    # Behaviour
    # ------------------------------------------------------------------ #
    def deposit(self, amount: Money) -> None:
        if amount.cents < 0:
            raise ValidationError("Deposit amount must not be negative.")
        self._balance = self._balance + amount

    def withdraw(self, amount: Money) -> None:
        if amount.cents < 0:
            raise ValidationError("Withdrawal amount must not be negative.")
        if amount > self._balance:
            raise InsufficientFundsError(
                f"Cannot withdraw {amount} from '{self.name}': "
                f"balance is {self._balance}."
            )
        self._balance = self._balance - amount

    # ------------------------------------------------------------------ #
    # Polymorphic contract (abstract; every subclass overrides both)
    # ------------------------------------------------------------------ #
    @property
    @abstractmethod
    def account_type(self) -> str:
        """Return the persisted type label, e.g. ``"savings"``."""

    @abstractmethod
    def monthly_interest(self) -> Money:
        """Project this month's interest."""

    @property
    def kind(self) -> str:
        return "Account"

    def summary_line(self) -> str:
        return f"{self.name} · {self.account_type} · {self._balance}"

    def validate(self) -> None:
        if not self.name.strip():
            raise ValidationError("Account name must not be empty.")
        if self._apy_bps < 0:
            raise ValidationError("APY basis points must not be negative.")


class CashAccount(Account):
    """A day-to-day checking account: no interest."""

    @property
    def account_type(self) -> str:
        return CHECKING

    def monthly_interest(self) -> Money:
        return Money.zero()


class SavingsAccount(Account):
    """An interest-bearing savings account."""

    @property
    def account_type(self) -> str:
        return SAVINGS

    def monthly_interest(self) -> Money:
        monthly_rate = Decimal(str(self._apy_bps)) / Decimal(10000) / Decimal(12)
        return self._balance * monthly_rate


class CreditAccount(Account):
    """A credit line; a negative balance represents money owed."""

    @property
    def account_type(self) -> str:
        return CREDIT

    def monthly_interest(self) -> Money:
        # Interest is only charged on a negative (owed) balance.
        if self._balance.cents >= 0:
            return Money.zero()
        monthly_rate = Decimal(str(self._apy_bps)) / Decimal(10000) / Decimal(12)
        return (-self._balance) * monthly_rate


class BrokerageAccount(Account):
    """A brokerage cash sweep earning the configured rate."""

    @property
    def account_type(self) -> str:
        return BROKERAGE

    def monthly_interest(self) -> Money:
        monthly_rate = Decimal(str(self._apy_bps)) / Decimal(10000) / Decimal(12)
        return self._balance * monthly_rate


_ACCOUNT_CLASSES: dict[str, type[Account]] = {
    CHECKING: CashAccount,
    SAVINGS: SavingsAccount,
    CREDIT: CreditAccount,
    BROKERAGE: BrokerageAccount,
}


def build_account(
    account_type: str,
    name: str,
    balance: Money,
    entity_id: int | None = None,
    institution: str | None = None,
    is_active: bool = True,
    apy_bps: float = 0.0,
) -> Account:
    """Factory that maps a stored ``account_type`` back to its subclass."""
    try:
        cls = _ACCOUNT_CLASSES[account_type]
    except KeyError:
        raise ValidationError(f"Unknown account type '{account_type}'.") from None
    return cls(
        name=name,
        balance=balance,
        entity_id=entity_id,
        institution=institution,
        is_active=is_active,
        apy_bps=apy_bps,
    )
