"""Unit tests for the desktop domain layer (pure Python, no database).

These exercise the OOP requirements directly: encapsulation, the account and
transaction inheritance hierarchies, polymorphism, abstract-class enforcement
and the goal composition.
"""

from __future__ import annotations

import datetime as dt

import pytest
from app.desktop.domain.account import (
    Account,
    BrokerageAccount,
    CashAccount,
    CreditAccount,
    SavingsAccount,
    build_account,
)
from app.desktop.domain.category import Category
from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import (
    AppError,
    InsufficientFundsError,
    NotFoundError,
    ValidationError,
)
from app.desktop.domain.goal import Goal, GoalContribution
from app.desktop.domain.holding import Holding
from app.desktop.domain.money import Money
from app.desktop.domain.transaction import (
    ExpenseTransaction,
    IncomeTransaction,
    build_transaction,
)
from app.desktop.domain.workspace import Workspace

TODAY = dt.date(2026, 12, 4)


# --------------------------------------------------------------------------- #
# Money value object
# --------------------------------------------------------------------------- #
def test_money_from_major_rounds_half_up() -> None:
    assert Money.from_major("12.345").cents == 1235
    assert Money.from_major(10).cents == 1000


def test_money_arithmetic_returns_new_instances() -> None:
    start = Money(1000)
    result = start + Money(250)
    assert result == Money(1250)
    assert start == Money(1000)  # original is untouched (immutable)
    assert (Money(500) - Money(200)) == Money(300)
    assert (-Money(75)) == Money(-75)


def test_money_scalar_multiplication() -> None:
    assert Money(1000) * 3 == Money(3000)
    assert 3 * Money(1000) == Money(3000)


def test_money_formatting_and_comparison() -> None:
    assert Money(123450).format() == "$1,234.50"
    assert Money(-500).format() == "-$5.00"
    assert Money(100) < Money(200)
    assert Money(200) >= Money(200)
    assert str(Money(50)) == "$0.50"


def test_money_rejects_non_integer_cents() -> None:
    with pytest.raises(TypeError):
        Money("ten")  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# Abstract class / interface enforcement
# --------------------------------------------------------------------------- #
def test_financial_entity_is_abstract() -> None:
    with pytest.raises(TypeError):
        FinancialEntity("cannot instantiate")  # type: ignore[abstract]


def test_account_base_is_abstract() -> None:
    with pytest.raises(TypeError):
        Account("Base", Money.zero())  # type: ignore[abstract]


# --------------------------------------------------------------------------- #
# Encapsulation on the entity base
# --------------------------------------------------------------------------- #
def test_entity_name_is_validated_and_trimmed() -> None:
    account = CashAccount("  Wallet  ", Money(0))
    assert account.name == "Wallet"
    with pytest.raises(ValidationError):
        account.name = "   "


def test_entity_describe_uses_polymorphic_kind() -> None:
    account = SavingsAccount("Rainy day", Money(10000))
    assert account.describe().startswith("Account: ")


# --------------------------------------------------------------------------- #
# Account hierarchy + polymorphism
# --------------------------------------------------------------------------- #
def test_savings_account_projects_monthly_interest() -> None:
    account = SavingsAccount("Savings", Money(120_000), apy_bps=1200)  # 12% APY
    assert account.monthly_interest() == Money(1200)


def test_cash_account_earns_no_interest() -> None:
    assert CashAccount("Checking", Money(500_000)).monthly_interest() == Money.zero()


def test_credit_account_charges_interest_only_when_negative() -> None:
    owing = CreditAccount("Card", Money(-100_000), apy_bps=2400)  # 24% APR
    paid_off = CreditAccount("Card", Money(0), apy_bps=2400)
    assert owing.monthly_interest() == Money(2000)
    assert paid_off.monthly_interest() == Money.zero()


def test_brokerage_account_earns_interest() -> None:
    account = BrokerageAccount("Sweep", Money(60_000), apy_bps=600)
    assert account.monthly_interest() == Money(300)


def test_account_type_is_polymorphic() -> None:
    accounts = [
        CashAccount("a", Money(0)),
        SavingsAccount("b", Money(0)),
        CreditAccount("c", Money(0)),
        BrokerageAccount("d", Money(0)),
    ]
    assert [a.account_type for a in accounts] == [
        "checking",
        "savings",
        "credit",
        "brokerage",
    ]


def test_withdraw_beyond_balance_raises_insufficient_funds() -> None:
    account = CashAccount("Checking", Money(5000))
    with pytest.raises(InsufficientFundsError):
        account.withdraw(Money(6000))
    assert account.balance == Money(5000)


def test_deposit_and_withdraw_update_balance() -> None:
    account = CashAccount("Checking", Money(5000))
    account.deposit(Money(2500))
    account.withdraw(Money(1500))
    assert account.balance == Money(6000)


def test_build_account_maps_type_to_subclass() -> None:
    account = build_account("savings", "Savings", Money(0), apy_bps=100)
    assert isinstance(account, SavingsAccount)
    with pytest.raises(ValidationError):
        build_account("crypto", "X", Money(0))


# --------------------------------------------------------------------------- #
# Transaction hierarchy + polymorphism
# --------------------------------------------------------------------------- #
def _expense_category() -> Category:
    return Category("Groceries", "expense")


def test_income_and_expense_sign_the_amount() -> None:
    income = IncomeTransaction("Salary", Money(1_000_00), TODAY)
    expense = ExpenseTransaction("Groceries", Money(50_00), TODAY)
    assert income.signed_amount() == Money(100_000)
    assert expense.signed_amount() == Money(-5_000)


def test_transaction_type_is_polymorphic() -> None:
    income = build_transaction("income", "Salary", Money(100), TODAY)
    expense = build_transaction("expense", "Food", Money(100), TODAY)
    assert income.transaction_type == "income"
    assert expense.transaction_type == "expense"


def test_transaction_validate_rejects_category_type_mismatch() -> None:
    category = Category("Salary", "income")
    txn = ExpenseTransaction("Salary", Money(100), TODAY, category=category)
    with pytest.raises(ValidationError):
        txn.validate()


def test_transaction_validate_rejects_non_positive_amount() -> None:
    with pytest.raises(ValidationError):
        ExpenseTransaction("Food", Money(0), TODAY).validate()


# --------------------------------------------------------------------------- #
# Goal composition
# --------------------------------------------------------------------------- #
def test_goal_owns_its_contributions() -> None:
    goal = Goal("Vacation", Money(500_000))
    goal.add_contribution(GoalContribution(Money(50_000), TODAY))
    goal.add_contribution(GoalContribution(Money(25_000), TODAY))
    assert goal.current == Money(75_000)
    assert len(goal.contributions) == 2
    assert goal.progress_pct() == 15.0


def test_contribution_rejects_non_positive_amount() -> None:
    with pytest.raises(ValidationError):
        GoalContribution(Money(0), TODAY)


def test_goal_pacing_maths() -> None:
    goal = Goal(
        "Car",
        Money(120_000),
        monthly_allocation=Money(10_000),
        target_date=dt.date(2027, 12, 4),
    )
    assert goal.months_remaining(TODAY) == 12
    assert goal.required_monthly(TODAY) == Money(10_000)
    assert goal.is_on_track(TODAY) is True
    assert goal.projected_completion(TODAY) == dt.date(2027, 12, 4)


def test_goal_validate_rejects_empty_name() -> None:
    with pytest.raises(ValidationError):
        Goal("", Money(100)).validate()


# --------------------------------------------------------------------------- #
# Holding valuation
# --------------------------------------------------------------------------- #
def test_holding_market_value_and_gain() -> None:
    holding = Holding(
        "AAPL", "Apple", 10.0, avg_cost=Money(150_00), price=Money(180_00)
    )
    assert holding.market_value() == Money(180_000)
    assert holding.cost_basis() == Money(150_000)
    assert holding.unrealized_gain() == Money(30_000)
    assert holding.gain_pct() == 20.0


# --------------------------------------------------------------------------- #
# Workspace aggregate + polymorphic roll-ups
# --------------------------------------------------------------------------- #
def test_workspace_net_worth_rolls_up_accounts_and_holdings() -> None:
    workspace = Workspace()
    workspace.add_account(CashAccount("Checking", Money(100_000)))
    workspace.add_holding(
        Holding("VTI", "Total Market", 2.0, avg_cost=Money(100_00), price=Money(120_00))
    )
    assert workspace.total_balance() == Money(100_000)
    assert workspace.holdings_value() == Money(24_000)
    assert workspace.net_worth() == Money(124_000)


def test_workspace_monthly_interest_is_polymorphic_sum() -> None:
    workspace = Workspace()
    workspace.add_account(CashAccount("Checking", Money(100_000)))
    workspace.add_account(SavingsAccount("Savings", Money(120_000), apy_bps=1200))
    assert workspace.monthly_interest_projection() == Money(1200)


def test_workspace_savings_rate_and_totals_by_category() -> None:
    workspace = Workspace()
    salary = Category("Salary", "income")
    groceries = Category("Groceries", "expense")
    transactions = [
        IncomeTransaction("Salary", Money(1_000_00), TODAY, category=salary),
        ExpenseTransaction("Groceries", Money(250_00), TODAY, category=groceries),
    ]
    assert workspace.income_total(transactions) == Money(100_000)
    assert workspace.expense_total(transactions) == Money(-25_000)
    assert workspace.savings_rate(transactions) == 75.0

    totals = workspace.totals_by_category(transactions)
    assert totals["Salary"] == Money(100_000)
    assert totals["Groceries"] == Money(-25_000)


def test_workspace_account_by_id_raises_when_missing() -> None:
    with pytest.raises(NotFoundError):
        Workspace().account_by_id(999)


# --------------------------------------------------------------------------- #
# Exception hierarchy
# --------------------------------------------------------------------------- #
def test_insufficient_funds_is_a_validation_and_app_error() -> None:
    error = InsufficientFundsError("nope")
    assert isinstance(error, ValidationError)
    assert isinstance(error, AppError)
    assert error.message == "nope"
