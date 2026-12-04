"""Repository layer: persistence adapters behind the :class:`Repository` interface."""

from app.desktop.repositories.base import Repository
from app.desktop.repositories.sqlalchemy_repositories import (
    AccountRepository,
    CategoryRepository,
    GoalRepository,
    HoldingRepository,
    TransactionRepository,
)

__all__ = [
    "AccountRepository",
    "CategoryRepository",
    "GoalRepository",
    "HoldingRepository",
    "Repository",
    "TransactionRepository",
]
