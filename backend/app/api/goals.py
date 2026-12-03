from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.goal import (
    AllocationsIn,
    AllocationsOut,
    GoalContributionIn,
    GoalContributionOut,
    GoalIn,
    GoalOut,
    GoalsOut,
    GoalsPreview,
    GoalUpdate,
    RebalanceOut,
)
from app.services import goal_service

router = APIRouter(prefix="/api/goals", tags=["goals"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/preview", response_model=GoalsPreview)
def goals_preview(db: DbSession) -> GoalsPreview:
    """Read-only goal preview for the Dashboard's 3-card section."""
    return goal_service.preview(db)


@router.put("/allocations", response_model=AllocationsOut)
def set_allocations(body: AllocationsIn, db: DbSession) -> AllocationsOut:
    """Atomically persist every slider value and return the unallocated cushion."""
    return goal_service.set_allocations(db, body)


@router.post("/rebalance", response_model=RebalanceOut)
def rebalance(db: DbSession) -> RebalanceOut:
    """Auto-Rebalance Solver: move surplus pacing onto behind-schedule goals."""
    return goal_service.rebalance(db)


@router.get("", response_model=GoalsOut)
def list_goals(db: DbSession) -> GoalsOut:
    """KPI summary plus every active goal with its computed pacing fields."""
    return goal_service.list_goals(db)


@router.post("", response_model=GoalOut, status_code=status.HTTP_201_CREATED)
def create_goal(body: GoalIn, db: DbSession) -> GoalOut:
    return goal_service.create_goal(db, body)


@router.get("/{goal_id}", response_model=GoalOut)
def get_goal(goal_id: int, db: DbSession) -> GoalOut:
    return goal_service.get_goal(db, goal_id)


@router.put("/{goal_id}", response_model=GoalOut)
def update_goal(goal_id: int, body: GoalUpdate, db: DbSession) -> GoalOut:
    return goal_service.update_goal(db, goal_id, body)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(goal_id: int, db: DbSession) -> Response:
    goal_service.delete_goal(db, goal_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{goal_id}/contributions",
    response_model=GoalContributionOut,
    status_code=status.HTTP_201_CREATED,
)
def add_contribution(
    goal_id: int, body: GoalContributionIn, db: DbSession
) -> GoalContributionOut:
    return goal_service.add_contribution(db, goal_id, body)


@router.get("/{goal_id}/contributions", response_model=list[GoalContributionOut])
def list_contributions(goal_id: int, db: DbSession) -> list[GoalContributionOut]:
    return goal_service.list_contributions(db, goal_id)
