"""Goal use-cases: create goals and record contributions."""

from __future__ import annotations

import datetime as dt

from app.desktop.domain.errors import NotFoundError
from app.desktop.domain.goal import Goal, GoalContribution
from app.desktop.domain.money import Money
from app.desktop.repositories.sqlalchemy_repositories import GoalRepository


class GoalService:
    """Create goals and deposit into them (composition in action)."""

    def __init__(self, goals: GoalRepository) -> None:
        self._goals = goals

    def list_goals(self) -> list[Goal]:
        return self._goals.list_all()

    def get_goal(self, goal_id: int) -> Goal:
        goal = self._goals.get(goal_id)
        if goal is None:
            raise NotFoundError(f"Goal {goal_id} not found.")
        return goal

    def create_goal(
        self,
        *,
        name: str,
        target: Money,
        monthly_allocation: Money | None = None,
        target_date: dt.date | None = None,
        icon: str = "",
        current: Money | None = None,
    ) -> Goal:
        goal = Goal(
            name=name,
            target=target,
            monthly_allocation=monthly_allocation,
            target_date=target_date,
            icon=icon,
            current=current,
        )
        goal.validate()
        return self._goals.add(goal)

    def add_contribution(
        self,
        goal_id: int,
        *,
        amount: Money,
        contribution_date: dt.date,
        source: str = "manual",
        note: str | None = None,
    ) -> Goal:
        goal = self.get_goal(goal_id)
        contribution = GoalContribution(
            amount=amount,
            contribution_date=contribution_date,
            source=source,
            note=note,
        )
        goal.add_contribution(contribution)
        self._goals.update(goal)
        if goal.identifier is not None:
            self._goals.add_contribution(goal.identifier, contribution)
        return goal

    def delete_goal(self, goal_id: int) -> None:
        self._goals.delete(goal_id)
