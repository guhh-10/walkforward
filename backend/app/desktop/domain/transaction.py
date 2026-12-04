"""Transactions: an abstract parent with income/expense subclasses.

``signed_amount`` is polymorphic: income returns a positive amount, expense a
negative one, and the ledger simply sums whatever the concrete type exposes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from app.desktop.domain.category import Category
from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import ValidationError
from app.desktop.domain.money import Money

INCOME = "income"
EXPENSE = "expense"
TRANSACTION_TYPES = (INCOME, EXPENSE)


class Transaction(FinancialEntity, ABC):
    """Abstract money movement against a category and (optionally) an account."""

    def __init__(
        self,
        description: str,
        amount: Money,
        txn_date: date,
        entity_id: int | None = None,
        category: Category | None = None,
        account_id: int | None = None,
        note: str | None = None,
    ) -> None:
        super().__init__(description, entity_id)
        self._amount = amount
        self._date = txn_date
        self._category = category
        self._account_id = account_id
        self._note = note

    @property
    def amount(self) -> Money:
        """The unsigned magnitude of the movement."""
        return self._amount

    @property
    def date(self) -> date:
        return self._date

    @property
    def category(self) -> Category | None:
        return self._category

    @property
    def account_id(self) -> int | None:
        return self._account_id

    @property
    def note(self) -> str | None:
        return self._note

    # ------------------------------------------------------------------ #
    # Polymorphic contract
    # ------------------------------------------------------------------ #
    @property
    @abstractmethod
    def transaction_type(self) -> str:
        """Return ``"income"`` or ``"expense"``."""

    @abstractmethod
    def signed_amount(self) -> Money:
        """Return the amount with the direction applied."""

    # ------------------------------------------------------------------ #
    # Shared behaviour
    # ------------------------------------------------------------------ #
    @property
    def kind(self) -> str:
        return "Transaction"

    def summary_line(self) -> str:
        return f"{self._date.isoformat()} · {self.name} · {self.signed_amount()}"

    def validate(self) -> None:
        if not self.name.strip():
            raise ValidationError("Transaction description must not be empty.")
        if self._amount.cents <= 0:
            raise ValidationError("Transaction amount must be greater than zero.")
        if (
            self._category is not None
            and self._category.category_type != self.transaction_type
        ):
            raise ValidationError(
                f"Category '{self._category.name}' is {self._category.category_type}, "
                f"but this is a {self.transaction_type} transaction."
            )


class IncomeTransaction(Transaction):
    """Money coming in: a positive signed amount."""

    @property
    def transaction_type(self) -> str:
        return INCOME

    def signed_amount(self) -> Money:
        return self._amount


class ExpenseTransaction(Transaction):
    """Money going out: a negative signed amount."""

    @property
    def transaction_type(self) -> str:
        return EXPENSE

    def signed_amount(self) -> Money:
        return -self._amount


_TRANSACTION_CLASSES: dict[str, type[Transaction]] = {
    INCOME: IncomeTransaction,
    EXPENSE: ExpenseTransaction,
}


def build_transaction(
    transaction_type: str,
    description: str,
    amount: Money,
    txn_date: date,
    entity_id: int | None = None,
    category: Category | None = None,
    account_id: int | None = None,
    note: str | None = None,
) -> Transaction:
    """Factory that maps a stored ``type`` back to its concrete subclass."""
    try:
        cls = _TRANSACTION_CLASSES[transaction_type]
    except KeyError:
        raise ValidationError(
            f"Unknown transaction type '{transaction_type}'."
        ) from None
    return cls(
        description=description,
        amount=amount,
        txn_date=txn_date,
        entity_id=entity_id,
        category=category,
        account_id=account_id,
        note=note,
    )
