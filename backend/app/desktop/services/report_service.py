"""Reporting use-cases: build the workspace aggregate and its dashboards."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from app.desktop.domain.account import Account
from app.desktop.domain.category import Category
from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.goal import Goal
from app.desktop.domain.holding import Holding
from app.desktop.domain.money import Money
from app.desktop.domain.transaction import Transaction
from app.desktop.domain.workspace import Workspace
from app.desktop.repositories.base import Repository


@dataclass(frozen=True, slots=True)
class DashboardSummary:
    """Immutable snapshot consumed by the Dashboard view."""

    net_worth: Money
    balance: Money
    holdings_value: Money
    monthly_interest: Money
    income: Money
    expense: Money
    savings_rate: float
    account_count: int
    transaction_count: int
    goal_count: int
    currency_symbol: str

    def rows(self) -> list[tuple[str, str]]:
        def money(amount: Money) -> str:
            return amount.format(self.currency_symbol)

        return [
            ("Net worth", money(self.net_worth)),
            ("Cash balance", money(self.balance)),
            ("Investments", money(self.holdings_value)),
            ("Projected monthly interest", money(self.monthly_interest)),
            ("This month income", money(self.income)),
            ("This month expense", money(self.expense)),
            ("Savings rate", f"{self.savings_rate:.1f}%"),
            ("Accounts", str(self.account_count)),
            ("Transactions", str(self.transaction_count)),
            ("Goals", str(self.goal_count)),
        ]


class ReportService:
    """Loads the aggregate and derives dashboard/report figures from it."""

    def __init__(
        self,
        accounts: Repository[Account],
        categories: Repository[Category],
        goals: Repository[Goal],
        holdings: Repository[Holding],
        transactions: Repository[Transaction],
    ) -> None:
        self._accounts = accounts
        self._categories = categories
        self._goals = goals
        self._holdings = holdings
        self._transactions = transactions

    def load_workspace(self) -> Workspace:
        """Rehydrate the aggregate root from every repository."""
        workspace = Workspace()
        for category in self._categories.list_all():
            workspace.add_category(category)
        for account in self._accounts.list_all():
            workspace.add_account(account)
        for goal in self._goals.list_all():
            workspace.add_goal(goal)
        for holding in self._holdings.list_all():
            workspace.add_holding(holding)
        return workspace

    def dashboard_summary(self, today: dt.date | None = None) -> DashboardSummary:
        reference = today or dt.date.today()
        workspace = self.load_workspace()
        transactions = self._transactions.list_all()
        month = [
            t
            for t in transactions
            if t.date.year == reference.year and t.date.month == reference.month
        ]
        return DashboardSummary(
            net_worth=workspace.net_worth(),
            balance=workspace.total_balance(),
            holdings_value=workspace.holdings_value(),
            monthly_interest=workspace.monthly_interest_projection(),
            income=workspace.income_total(month),
            expense=-workspace.expense_total(month),
            savings_rate=workspace.savings_rate(month),
            account_count=len(workspace.accounts),
            transaction_count=len(transactions),
            goal_count=len(workspace.goals),
            currency_symbol=workspace.currency_symbol(),
        )

    def category_breakdown(self) -> list[tuple[str, Money]]:
        workspace = self.load_workspace()
        totals = workspace.totals_by_category(self._transactions.list_all())
        return sorted(totals.items(), key=lambda item: item[1].cents)

    def text_report(self) -> str:
        """Render every entity through the polymorphic :class:`Reportable` API."""
        workspace = self.load_workspace()
        entities: list[FinancialEntity] = [
            *workspace.accounts,
            *workspace.goals,
            *workspace.holdings,
        ]
        lines = ["WalkForward Desktop Report", "=" * 26]
        for entity in entities:
            lines.append(entity.report_title())
            for label, value in entity.report_fields().items():
                lines.append(f"  {label}: {value}")
            lines.append("")
        return "\n".join(lines).rstrip()
