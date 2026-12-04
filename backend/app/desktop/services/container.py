"""Composition root: wire repositories and services for the GUI.

The GUI never constructs repositories itself; it asks for a ready-made
:class:`ServiceContainer`, so the persistence choice lives in exactly one place.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.database.connection import SessionLocal
from app.desktop.repositories.sqlalchemy_repositories import (
    AccountRepository,
    CategoryRepository,
    GoalRepository,
    HoldingRepository,
    TransactionRepository,
)
from app.desktop.services.account_service import AccountService
from app.desktop.services.category_service import CategoryService
from app.desktop.services.goal_service import GoalService
from app.desktop.services.portfolio_service import PortfolioService
from app.desktop.services.report_service import ReportService
from app.desktop.services.transaction_service import TransactionService


@dataclass(frozen=True, slots=True)
class ServiceContainer:
    """Every application service the GUI may use."""

    accounts: AccountService
    categories: CategoryService
    transactions: TransactionService
    goals: GoalService
    portfolio: PortfolioService
    reports: ReportService


def build_services(
    session_factory: sessionmaker[Session] | None = None,
) -> ServiceContainer:
    """Build the full service graph against the given (or default) session."""
    factory = session_factory or SessionLocal

    account_repo = AccountRepository(factory)
    category_repo = CategoryRepository(factory)
    transaction_repo = TransactionRepository(factory)
    goal_repo = GoalRepository(factory)
    holding_repo = HoldingRepository(factory)

    return ServiceContainer(
        accounts=AccountService(account_repo),
        categories=CategoryService(category_repo),
        transactions=TransactionService(transaction_repo, category_repo),
        goals=GoalService(goal_repo),
        portfolio=PortfolioService(holding_repo),
        reports=ReportService(
            account_repo, category_repo, goal_repo, holding_repo, transaction_repo
        ),
    )
