"""Generic repository interface (the Dependency-Inversion boundary).

Services depend on this abstraction, never on a concrete storage engine, so the
persistence detail can be swapped without touching business rules.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from app.desktop.domain.entity import FinancialEntity

T = TypeVar("T", bound=FinancialEntity)


class Repository(ABC, Generic[T]):
    """CRUD contract for a single entity type."""

    @abstractmethod
    def add(self, entity: T) -> T:
        """Persist a new entity and return it (with its id attached)."""

    @abstractmethod
    def get(self, entity_id: int) -> T | None:
        """Return the entity with ``entity_id`` or ``None``."""

    @abstractmethod
    def list_all(self) -> list[T]:
        """Return every stored entity."""

    @abstractmethod
    def update(self, entity: T) -> T:
        """Persist changes to an existing entity and return it."""

    @abstractmethod
    def delete(self, entity_id: int) -> None:
        """Remove the entity with ``entity_id`` (no-op if missing)."""
