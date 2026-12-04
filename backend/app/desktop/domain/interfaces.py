"""Interfaces (abstract, implementation-free contracts) for the domain.

Python has no dedicated ``interface`` keyword, so an :class:`abc.ABC` with only
abstract members is the idiomatic stand-in. Unlike the rich
:class:`~app.desktop.domain.entity.FinancialEntity` abstract class, these
interfaces carry **no state and no concrete behaviour**.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping


class Identifiable(ABC):
    """Contract for entities that carry a stable identity."""

    @property
    @abstractmethod
    def identifier(self) -> int | None:
        """Return the persistence id, or ``None`` before the entity is stored."""


class Reportable(ABC):
    """Contract for anything that can render itself into a report."""

    @abstractmethod
    def report_title(self) -> str:
        """Return the human-readable report title for this entity."""

    @abstractmethod
    def report_fields(self) -> Mapping[str, str]:
        """Return ordered ``label -> value`` pairs for the report body."""
