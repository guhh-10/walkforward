"""The abstract base class shared by every financial entity.

:class:`FinancialEntity` is an *abstract class* (not an interface): it owns
state (``_name``, ``_id``) and provides concrete behaviour (``describe``,
``report_fields``) while forcing subclasses to supply ``kind``,
``summary_line`` and ``validate``. This is the classic Template Method shape.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from app.desktop.domain.errors import ValidationError
from app.desktop.domain.interfaces import Identifiable, Reportable

if TYPE_CHECKING:
    from collections.abc import Mapping


class FinancialEntity(Identifiable, Reportable, ABC):
    """Abstract base for all domain entities."""

    def __init__(self, name: str, entity_id: int | None = None) -> None:
        self._id = entity_id
        self._name = ""
        self.name = name  # routed through the validating setter

    # ------------------------------------------------------------------ #
    # Encapsulated state
    # ------------------------------------------------------------------ #
    @property
    def identifier(self) -> int | None:
        return self._id

    def attach_identifier(self, entity_id: int) -> None:
        """Record the persistence id; called by repositories after an insert."""
        self._id = entity_id

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValidationError("Name must not be empty.")
        self._name = cleaned

    # ------------------------------------------------------------------ #
    # Abstract behaviour implemented by every concrete entity
    # ------------------------------------------------------------------ #
    @property
    @abstractmethod
    def kind(self) -> str:
        """A short label such as ``"Account"`` or ``"Goal"``."""

    @abstractmethod
    def summary_line(self) -> str:
        """Return a one-line description for list views."""

    @abstractmethod
    def validate(self) -> None:
        """Raise :class:`ValidationError` when the entity breaks an invariant."""

    # ------------------------------------------------------------------ #
    # Concrete behaviour shared by all entities
    # ------------------------------------------------------------------ #
    def describe(self) -> str:
        """Template method: ``kind`` + ``summary_line``."""
        return f"{self.kind}: {self.summary_line()}"

    def report_title(self) -> str:
        return f"{self.kind} · {self.name}"

    def report_fields(self) -> Mapping[str, str]:
        return {
            "Id": "" if self._id is None else str(self._id),
            "Name": self._name,
            "Summary": self.summary_line(),
        }
