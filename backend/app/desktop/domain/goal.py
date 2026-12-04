"""Goals and their contributions.

A :class:`Goal` is composed of :class:`GoalContribution` objects (composition):
a contribution has no independent life outside its goal, and the goal owns the
collection. ``required_monthly`` and ``projected_completion`` reuse the same
pacing maths the web backend exposes through the goals API.
"""

from __future__ import annotations

import calendar
import datetime as dt

from app.desktop.domain.entity import FinancialEntity
from app.desktop.domain.errors import ValidationError
from app.desktop.domain.money import Money

# A projection further out than this is treated as "never at the current pace".
_MAX_PROJECTION_MONTHS = 1200


def _add_months(start: dt.date, months: int) -> dt.date:
    index = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return dt.date(year, month, day)


class GoalContribution:
    """A single deposit into a goal (part of the goal's composition)."""

    def __init__(
        self,
        amount: Money,
        contribution_date: dt.date,
        source: str = "manual",
        note: str | None = None,
        entity_id: int | None = None,
    ) -> None:
        if amount.cents <= 0:
            raise ValidationError("Contribution amount must be greater than zero.")
        if source not in ("automated", "manual"):
            raise ValidationError("Contribution source must be automated or manual.")
        self._amount = amount
        self._date = contribution_date
        self._source = source
        self._note = note
        self._id = entity_id

    @property
    def identifier(self) -> int | None:
        return self._id

    def attach_identifier(self, entity_id: int) -> None:
        """Record the persistence id; called by repositories after an insert."""
        self._id = entity_id

    @property
    def amount(self) -> Money:
        return self._amount

    @property
    def date(self) -> dt.date:
        return self._date

    @property
    def source(self) -> str:
        return self._source

    @property
    def note(self) -> str | None:
        return self._note

    def summary_line(self) -> str:
        return f"{self._date.isoformat()} · {self._source} · {self._amount}"


class Goal(FinancialEntity):
    """A savings goal with a target, an allocation and its contributions."""

    def __init__(
        self,
        name: str,
        target: Money,
        entity_id: int | None = None,
        current: Money | None = None,
        monthly_allocation: Money | None = None,
        target_date: dt.date | None = None,
        icon: str = "",
        is_archived: bool = False,
    ) -> None:
        super().__init__(name, entity_id)
        self._target = target
        self._current = current if current is not None else Money.zero()
        self._monthly_allocation = (
            monthly_allocation if monthly_allocation is not None else Money.zero()
        )
        self._target_date = target_date
        self._icon = icon
        self._is_archived = is_archived
        # Composition: the goal owns its contributions.
        self._contributions: list[GoalContribution] = []

    # ------------------------------------------------------------------ #
    # State
    # ------------------------------------------------------------------ #
    @property
    def target(self) -> Money:
        return self._target

    @property
    def current(self) -> Money:
        return self._current

    @property
    def monthly_allocation(self) -> Money:
        return self._monthly_allocation

    @monthly_allocation.setter
    def monthly_allocation(self, value: Money) -> None:
        if value.cents < 0:
            raise ValidationError("Monthly allocation must not be negative.")
        self._monthly_allocation = value

    @property
    def target_date(self) -> dt.date | None:
        return self._target_date

    @property
    def icon(self) -> str:
        return self._icon

    @property
    def is_archived(self) -> bool:
        return self._is_archived

    @property
    def contributions(self) -> tuple[GoalContribution, ...]:
        """Read-only view over the owned contributions."""
        return tuple(self._contributions)

    # ------------------------------------------------------------------ #
    # Behaviour
    # ------------------------------------------------------------------ #
    def add_contribution(self, contribution: GoalContribution) -> None:
        """Record a deposit and advance the funded amount."""
        self._contributions.append(contribution)
        self._current = self._current + contribution.amount

    def restore_contributions(self, contributions: list[GoalContribution]) -> None:
        """Rehydrate the owned collection without touching the funded amount."""
        self._contributions = list(contributions)

    def progress_pct(self) -> float:
        if self._target.cents <= 0:
            return 0.0
        return round(self._current.cents / self._target.cents * 100, 2)

    def remaining(self) -> Money:
        return Money(max(self._target.cents - self._current.cents, 0))

    def months_remaining(self, today: dt.date) -> int | None:
        if self._target_date is None:
            return None
        raw = (self._target_date.year - today.year) * 12 + (
            self._target_date.month - today.month
        )
        return max(raw, 0)

    def required_monthly(self, today: dt.date) -> Money:
        remaining = self.remaining()
        months = self.months_remaining(today)
        if remaining.is_zero or months is None:
            return Money.zero()
        if months <= 0:
            return remaining
        return Money(-(-remaining.cents // months))  # ceil division

    def projected_completion(self, today: dt.date) -> dt.date | None:
        remaining = self.remaining()
        if remaining.is_zero:
            return today
        if self._monthly_allocation.cents <= 0:
            return None
        months = -(-remaining.cents // self._monthly_allocation.cents)
        if months > _MAX_PROJECTION_MONTHS:
            return None
        return _add_months(today, months)

    def is_on_track(self, today: dt.date) -> bool:
        return self._monthly_allocation >= self.required_monthly(today)

    @property
    def kind(self) -> str:
        return "Goal"

    def summary_line(self) -> str:
        return (
            f"{self.name} · {self.progress_pct():.1f}% · "
            f"{self._current} / {self._target}"
        )

    def validate(self) -> None:
        if not self.name.strip():
            raise ValidationError("Goal name must not be empty.")
        if self._target.cents <= 0:
            raise ValidationError("Goal target must be greater than zero.")
        if self._current.cents < 0:
            raise ValidationError("Goal funded amount must not be negative.")
