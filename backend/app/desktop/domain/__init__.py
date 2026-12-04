"""Domain layer: pure-Python OOP model, independent of any persistence or GUI."""

from app.desktop.domain.account import (
    Account,
    BrokerageAccount,
    CashAccount,
    CreditAccount,
    SavingsAccount,
)
from app.desktop.domain.category import Category
from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.goal import Goal, GoalContribution
from app.desktop.domain.holding import Holding
from app.desktop.domain.interfaces import Identifiable, Reportable
from app.desktop.domain.money import Money
from app.desktop.domain.transaction import (
    ExpenseTransaction,
    IncomeTransaction,
    Transaction,
)
from app.desktop.domain.workspace import Workspace

__all__ = [
    "Account",
    "BrokerageAccount",
    "CashAccount",
    "Category",
    "CreditAccount",
    "ExpenseTransaction",
    "FinancialEntity",
    "Goal",
    "GoalContribution",
    "Holding",
    "Identifiable",
    "IncomeTransaction",
    "Money",
    "Reportable",
    "SavingsAccount",
    "Transaction",
    "Workspace",
]
