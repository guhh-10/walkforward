"""The workspace aggregate root.

:class:`Workspace` *aggregates* the accounts, categories, goals and holdings the
user is tracking. It is the entry point the GUI talks to for dashboard figures,
and it exercises polymorphism by summing ``monthly_interest`` and
``signed_amount`` without caring about the concrete subclass behind each object.
"""

from __future__ import annotations

from app.desktop.domain.account import Account
from app.desktop.domain.category import Category
from app.desktop.domain.errors import NotFoundError
from app.desktop.domain.goal import Goal
from app.desktop.domain.holding import Holding
from app.desktop.domain.money import Money
from app.desktop.domain.transaction import Transaction


class Workspace:
    """Aggregate root holding the user's financial entities."""

    def __init__(
        self,
        name: str = "My Workspace",
        currency: str = "USD",
        locale: str = "en",
    ) -> None:
        self._name = name
        self._currency = currency
        self._locale = locale
        self._accounts: list[Account] = []
        self._categories: list[Category] = []
        self._goals: list[Goal] = []
        self._holdings: list[Holding] = []

    # ------------------------------------------------------------------ #
    # Identity
    # ------------------------------------------------------------------ #
    @property
    def name(self) -> str:
        return self._name

    @property
    def currency(self) -> str:
        return self._currency

    @property
    def locale(self) -> str:
        return self._locale

    def currency_symbol(self) -> str:
        return "Rp" if self._currency == "IDR" else "$"

    # ------------------------------------------------------------------ #
    # Aggregated collections (read-only views)
    # ------------------------------------------------------------------ #
    @property
    def accounts(self) -> tuple[Account, ...]:
        return tuple(self._accounts)

    @property
    def categories(self) -> tuple[Category, ...]:
        return tuple(self._categories)

    @property
    def goals(self) -> tuple[Goal, ...]:
        return tuple(self._goals)

    @property
    def holdings(self) -> tuple[Holding, ...]:
        return tuple(self._holdings)

    def add_account(self, account: Account) -> Account:
        self._accounts.append(account)
        return account

    def add_category(self, category: Category) -> Category:
        self._categories.append(category)
        return category

    def add_goal(self, goal: Goal) -> Goal:
        self._goals.append(goal)
        return goal

    def add_holding(self, holding: Holding) -> Holding:
        self._holdings.append(holding)
        return holding

    def account_by_id(self, account_id: int) -> Account:
        for account in self._accounts:
            if account.identifier == account_id:
                return account
        raise NotFoundError(f"Account {account_id} not found.")

    def category_by_id(self, category_id: int) -> Category:
        for category in self._categories:
            if category.identifier == category_id:
                return category
        raise NotFoundError(f"Category {category_id} not found.")

    def categories_of_type(self, category_type: str) -> list[Category]:
        return [c for c in self._categories if c.category_type == category_type]

    # ------------------------------------------------------------------ #
    # Polymorphic roll-ups
    # ------------------------------------------------------------------ #
    def total_balance(self) -> Money:
        return sum((a.balance for a in self._accounts), Money.zero())

    def holdings_value(self) -> Money:
        return sum((h.market_value() for h in self._holdings), Money.zero())

    def net_worth(self) -> Money:
        return self.total_balance() + self.holdings_value()

    def monthly_interest_projection(self) -> Money:
        """Sum ``monthly_interest()`` across every account — polymorphically."""
        return sum((a.monthly_interest() for a in self._accounts), Money.zero())

    def income_total(self, transactions: list[Transaction]) -> Money:
        return sum(
            (t.signed_amount() for t in transactions if t.signed_amount().cents > 0),
            Money.zero(),
        )

    def expense_total(self, transactions: list[Transaction]) -> Money:
        return sum(
            (t.signed_amount() for t in transactions if t.signed_amount().cents < 0),
            Money.zero(),
        )

    def savings_rate(self, transactions: list[Transaction]) -> float:
        income = self.income_total(transactions).cents
        if income <= 0:
            return 0.0
        expense = abs(self.expense_total(transactions).cents)
        return round((income - expense) / income * 100, 2)

    def upcoming_goals(self, limit: int = 3) -> list[Goal]:
        """The nearest-to-completion active goals, for the dashboard cards."""
        active = [g for g in self._goals if not g.is_archived]
        active.sort(key=lambda g: (-g.progress_pct(), g.name))
        return active[:limit]

    def totals_by_category(self, transactions: list[Transaction]) -> dict[str, Money]:
        """Sum signed amounts per category name (a collections-framework roll-up)."""
        totals: dict[str, Money] = {}
        for txn in transactions:
            label = txn.category.name if txn.category else "Uncategorized"
            totals[label] = totals.get(label, Money.zero()) + txn.signed_amount()
        return totals
