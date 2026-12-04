"""Integration tests for the desktop service layer.

The services are wired through the composition root against an in-memory
database (the shared ``session_factory`` fixture), so these tests also prove the
repository/mapper round-trip and that domain errors surface correctly.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterator

import pytest
from app.desktop.domain.errors import (
    DuplicateError,
    InsufficientFundsError,
    NotFoundError,
    ValidationError,
)
from app.desktop.domain.money import Money
from app.desktop.services import ServiceContainer, build_services
from sqlalchemy.orm import Session, sessionmaker

TODAY = dt.date(2026, 12, 4)


@pytest.fixture
def services(session_factory: sessionmaker[Session]) -> Iterator[ServiceContainer]:
    yield build_services(session_factory)


# --------------------------------------------------------------------------- #
# Accounts
# --------------------------------------------------------------------------- #
def test_create_and_list_accounts(services: ServiceContainer) -> None:
    services.accounts.create_account(
        name="Checking", account_type="checking", balance=Money(100_000)
    )
    listed = services.accounts.list_accounts()
    assert len(listed) == 1
    assert listed[0].name == "Checking"
    assert listed[0].account_type == "checking"
    assert listed[0].identifier is not None


def test_deposit_and_withdraw_persist(services: ServiceContainer) -> None:
    account = services.accounts.create_account(
        name="Savings", account_type="savings", balance=Money(50_000), apy_bps=600
    )
    assert account.identifier is not None
    services.accounts.deposit(account.identifier, Money(10_000))
    services.accounts.withdraw(account.identifier, Money(5_000))
    reloaded = services.accounts.get_account(account.identifier)
    assert reloaded.balance == Money(55_000)


def test_withdraw_beyond_balance_raises(services: ServiceContainer) -> None:
    account = services.accounts.create_account(
        name="Checking", account_type="checking", balance=Money(1_000)
    )
    assert account.identifier is not None
    with pytest.raises(InsufficientFundsError):
        services.accounts.withdraw(account.identifier, Money(2_000))


def test_get_missing_account_raises(services: ServiceContainer) -> None:
    with pytest.raises(NotFoundError):
        services.accounts.get_account(4242)


def test_delete_account_removes_it(services: ServiceContainer) -> None:
    account = services.accounts.create_account(
        name="Temp", account_type="checking", balance=Money(0)
    )
    assert account.identifier is not None
    services.accounts.delete_account(account.identifier)
    assert services.accounts.list_accounts() == []


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
def test_seeded_categories_are_available(services: ServiceContainer) -> None:
    expenses = services.categories.list_categories("expense")
    assert any(c.name == "Groceries" for c in expenses)


def test_duplicate_category_raises(services: ServiceContainer) -> None:
    with pytest.raises(DuplicateError):
        services.categories.create_category(name="Groceries", category_type="expense")


def test_create_category_then_list(services: ServiceContainer) -> None:
    services.categories.create_category(name="Pets", category_type="expense")
    names = {c.name for c in services.categories.list_categories("expense")}
    assert "Pets" in names


# --------------------------------------------------------------------------- #
# Transactions
# --------------------------------------------------------------------------- #
def _first_category_id(services: ServiceContainer, kind: str) -> int:
    category = services.categories.list_categories(kind)[0]
    assert category.identifier is not None
    return category.identifier


def test_create_transaction_persists_and_lists(services: ServiceContainer) -> None:
    account = services.accounts.create_account(
        name="Checking", account_type="checking", balance=Money(100_000)
    )
    category_id = _first_category_id(services, "expense")
    services.transactions.create_transaction(
        description="Weekly shop",
        amount=Money(75_00),
        transaction_type="expense",
        txn_date=TODAY,
        category_id=category_id,
        account_id=account.identifier,
    )
    listed = services.transactions.list_transactions()
    assert len(listed) == 1
    assert listed[0].name == "Weekly shop"
    assert listed[0].signed_amount() == Money(-7_500)


def test_create_transaction_with_mismatched_category_raises(
    services: ServiceContainer,
) -> None:
    income_id = _first_category_id(services, "income")
    with pytest.raises(ValidationError):
        services.transactions.create_transaction(
            description="Shop",
            amount=Money(100),
            transaction_type="expense",
            txn_date=TODAY,
            category_id=income_id,
        )


def test_create_transaction_with_missing_category_raises(
    services: ServiceContainer,
) -> None:
    with pytest.raises(NotFoundError):
        services.transactions.create_transaction(
            description="Shop",
            amount=Money(100),
            transaction_type="expense",
            txn_date=TODAY,
            category_id=999_999,
        )


def test_monthly_totals_split_income_and_expense(
    services: ServiceContainer,
) -> None:
    income_id = _first_category_id(services, "income")
    expense_id = _first_category_id(services, "expense")
    services.transactions.create_transaction(
        description="Salary",
        amount=Money(1_000_00),
        transaction_type="income",
        txn_date=TODAY,
        category_id=income_id,
    )
    services.transactions.create_transaction(
        description="Groceries",
        amount=Money(200_00),
        transaction_type="expense",
        txn_date=TODAY,
        category_id=expense_id,
    )
    income, expense = services.transactions.monthly_totals(TODAY.year, TODAY.month)
    assert income == Money(100_000)
    assert expense == Money(20_000)


# --------------------------------------------------------------------------- #
# Goals
# --------------------------------------------------------------------------- #
def test_create_goal_and_contribute(services: ServiceContainer) -> None:
    goal = services.goals.create_goal(
        name="Vacation", target=Money(500_000), monthly_allocation=Money(50_000)
    )
    assert goal.identifier is not None
    updated = services.goals.add_contribution(
        goal.identifier, amount=Money(25_000), contribution_date=TODAY
    )
    assert updated.current == Money(25_000)

    reloaded = services.goals.get_goal(goal.identifier)
    assert reloaded.current == Money(25_000)
    assert len(reloaded.contributions) == 1


def test_get_missing_goal_raises(services: ServiceContainer) -> None:
    with pytest.raises(NotFoundError):
        services.goals.get_goal(4242)


def test_create_goal_rejects_zero_target(services: ServiceContainer) -> None:
    with pytest.raises(ValidationError):
        services.goals.create_goal(name="Bad", target=Money(0))


def test_delete_goal(services: ServiceContainer) -> None:
    goal = services.goals.create_goal(name="Temp", target=Money(100))
    assert goal.identifier is not None
    services.goals.delete_goal(goal.identifier)
    assert services.goals.list_goals() == []


# --------------------------------------------------------------------------- #
# Portfolio
# --------------------------------------------------------------------------- #
def test_create_holding_and_total_value(services: ServiceContainer) -> None:
    services.portfolio.create_holding(
        ticker="aapl",
        name="Apple",
        shares=10.0,
        avg_cost=Money(150_00),
        price=Money(180_00),
    )
    holdings = services.portfolio.list_holdings()
    assert len(holdings) == 1
    assert holdings[0].ticker == "AAPL"  # normalised to upper case
    assert services.portfolio.total_value() == Money(180_000)


def test_create_holding_rejects_empty_ticker(services: ServiceContainer) -> None:
    with pytest.raises(ValidationError):
        services.portfolio.create_holding(
            ticker="  ",
            name="Apple",
            shares=1.0,
            avg_cost=Money(100),
            price=Money(100),
        )


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def test_dashboard_summary_reflects_workspace(services: ServiceContainer) -> None:
    services.accounts.create_account(
        name="Checking", account_type="checking", balance=Money(100_000)
    )
    services.portfolio.create_holding(
        ticker="VTI",
        name="Total Market",
        shares=2.0,
        avg_cost=Money(100_00),
        price=Money(120_00),
    )
    summary = services.reports.dashboard_summary(TODAY)
    assert summary.account_count == 1
    assert summary.goal_count == 0
    assert summary.balance == Money(100_000)
    assert summary.holdings_value == Money(24_000)
    assert summary.net_worth == Money(124_000)


def test_text_report_lists_entities(services: ServiceContainer) -> None:
    services.accounts.create_account(
        name="Checking", account_type="checking", balance=Money(100_000)
    )
    services.goals.create_goal(name="Vacation", target=Money(500_000))
    report = services.reports.text_report()
    assert "Account · Checking" in report
    assert "Goal · Vacation" in report
