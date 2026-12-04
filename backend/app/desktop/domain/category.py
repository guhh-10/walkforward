"""The :class:`Category` entity: a label applied to income or expense rows."""

from __future__ import annotations

from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import ValidationError

INCOME = "income"
EXPENSE = "expense"
CATEGORY_TYPES = (INCOME, EXPENSE)


class Category(FinancialEntity):
    """A named bucket such as *Groceries* (expense) or *Salary* (income)."""

    def __init__(
        self,
        name: str,
        category_type: str,
        entity_id: int | None = None,
        is_default: bool = False,
    ) -> None:
        super().__init__(name, entity_id)
        self._type = category_type
        self._is_default = is_default

    @property
    def category_type(self) -> str:
        return self._type

    @property
    def is_default(self) -> bool:
        return self._is_default

    @property
    def kind(self) -> str:
        return "Category"

    def summary_line(self) -> str:
        return f"{self.name} ({self._type})"

    def validate(self) -> None:
        if not self.name.strip():
            raise ValidationError("Category name must not be empty.")
        if self._type not in CATEGORY_TYPES:
            raise ValidationError(
                f"Category type must be one of {CATEGORY_TYPES}, got '{self._type}'."
            )
