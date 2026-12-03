from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Goal, GoalContribution


def list_active(db: Session) -> list[Goal]:
    """Every non-archived goal, soonest target date first (undated last)."""
    stmt = (
        select(Goal)
        .where(Goal.is_archived.is_(False))
        .order_by(Goal.target_date.is_(None), Goal.target_date, Goal.id)
    )
    return list(db.scalars(stmt))


def get_by_id(db: Session, goal_id: int) -> Goal | None:
    return db.get(Goal, goal_id)


def add(db: Session, goal: Goal) -> Goal:
    db.add(goal)
    db.flush()
    return goal


def delete(db: Session, goal: Goal) -> None:
    db.delete(goal)
    db.flush()


def add_contribution(db: Session, contribution: GoalContribution) -> GoalContribution:
    db.add(contribution)
    db.flush()
    return contribution


def list_contributions(db: Session, goal_id: int) -> list[GoalContribution]:
    """A goal's deposits, newest first."""
    stmt = (
        select(GoalContribution)
        .where(GoalContribution.goal_id == goal_id)
        .order_by(GoalContribution.contribution_date.desc(), GoalContribution.id.desc())
    )
    return list(db.scalars(stmt))
