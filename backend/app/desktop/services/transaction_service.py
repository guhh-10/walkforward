"""Transaction use-cases: the ledger of income and expense rows."""

from __future__ import annotations

import datetime as dt

from app.desktop.domain.category import Category
from app.desktop.domain.errors import NotFoundError, ValidationError
from app.desktop.domain.money import Money
from app.desktop.domain.transaction import Transaction, build_transaction
from app.desktop.repositories.base import Repository


class TransactionService:
    """Record and query transactions, resolving categories first."""

    def __init__(
        self,
        transactions: Repository[Transaction],
        categories: Repository[Category],
    ) -> None:
        self._transactions = transactions
        self._categories = categories

    def list_transactions(self) -> list[Transaction]:
        return self._transactions.list_all()

    def create_transaction(
        self,
        *,
        description: str,
        amount: Money,
        transaction_type: str,
        txn_date: dt.date,
        category_id: int,
        account_id: int | None = None,
        note: str | None = None,
    ) -> Transaction:
        category = self._categories.get(category_id)
        if category is None:
            raise NotFoundError(f"Category {category_id} does not exist.")
        if category.category_type != transaction_type:
            raise ValidationError(
                f"Category '{category.name}' is {category.category_type}, "
                f"but the transaction is {transaction_type}."
            )
        transaction = build_transaction(
            transaction_type=transaction_type,
            description=description,
            amount=amount,
            txn_date=txn_date,
            category=category,
            account_id=account_id,
            note=note,
        )
        transaction.validate()
        return self._transactions.add(transaction)

    def delete_transaction(self, transaction_id: int) -> None:
        self._transactions.delete(transaction_id)

    def monthly_totals(self, year: int, month: int) -> tuple[Money, Money]:
        """Return ``(income, expense)`` for a calendar month (expense positive)."""
        income = Money.zero()
        expense = Money.zero()
        for txn in self._transactions.list_all():
            if txn.date.year != year or txn.date.month != month:
                continue
            signed = txn.signed_amount()
            if signed.cents >= 0:
                income = income + signed
            else:
                expense = expense + (-signed)
        return income, expense
