from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.models.goal import Goal

HorizonType = Literal["short", "long"]


class GoalPreviewItem(BaseModel):
    """A goal as shown on the Dashboard's 3-card preview."""

    id: int
    name: str
    icon: str
    horizon_type: HorizonType
    current: float
    target: float
    pct: float  # current / target, 0-100
    monthly_allocation: float
    target_date: str | None  # YYYY-MM-DD

    @classmethod
    def from_model(cls, goal: "Goal") -> "GoalPreviewItem":
        pct = 0.0
        if goal.target_cents:
            pct = round(goal.current_cents / goal.target_cents * 100, 2)
        return cls(
            id=goal.id,
            name=goal.name,
            icon=goal.icon,
            horizon_type=cast(HorizonType, goal.horizon_type),
            current=goal.current_cents / 100,
            target=goal.target_cents / 100,
            pct=pct,
            monthly_allocation=goal.monthly_allocation_cents / 100,
            target_date=goal.target_date.isoformat() if goal.target_date else None,
        )


class GoalsPreview(BaseModel):
    items: list[GoalPreviewItem]
    total_count: int
    funded_pct: float  # total funded across every goal, 0-100
