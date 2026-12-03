import datetime as dt
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.models.goal import Goal, GoalContribution

HorizonType = Literal["short", "long"]
ContributionSource = Literal["automated", "manual"]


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


class GoalIn(BaseModel):
    """Create/update payload for a savings goal (amounts in major units)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    icon: str = Field(default="", max_length=60)
    horizon_type: HorizonType
    target: float = Field(default=0, ge=0)
    current: float = Field(default=0, ge=0)
    monthly_allocation: float = Field(default=0, ge=0)
    target_date: dt.date | None = None
    account_id: int | None = None


class GoalUpdate(BaseModel):
    """Partial update; only the provided fields are changed."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    icon: str | None = Field(default=None, max_length=60)
    horizon_type: HorizonType | None = None
    target: float | None = Field(default=None, ge=0)
    current: float | None = Field(default=None, ge=0)
    monthly_allocation: float | None = Field(default=None, ge=0)
    target_date: dt.date | None = None
    account_id: int | None = None
    is_archived: bool | None = None


class NextMilestone(BaseModel):
    goal_id: int
    name: str
    icon: str
    projected_date: str | None  # YYYY-MM-DD
    remaining: float


class GoalOut(BaseModel):
    """A goal plus its pacing math (§4.4 computed fields)."""

    id: int
    name: str
    icon: str
    horizon_type: HorizonType
    current: float
    target: float
    pct: float
    monthly_allocation: float
    target_date: str | None
    account_id: int | None
    is_archived: bool
    created_at: dt.datetime
    # computed
    months_remaining: int | None
    required_monthly: float
    pacing_delta: float
    projected_completion_date: str | None
    on_track: bool


class GoalsOut(BaseModel):
    """The Goals page: KPI summary plus every active goal with pacing."""

    total_target_capital: float
    currently_funded: float
    funded_pct: float
    monthly_allocation_total: float
    on_track_count: int
    total_count: int
    next_milestone: NextMilestone | None
    goals: list[GoalOut]


class GoalContributionIn(BaseModel):
    """A deposit into a goal; amounts are in major units."""

    model_config = ConfigDict(str_strip_whitespace=True)

    amount: float = Field(gt=0)
    contribution_date: dt.date
    source: ContributionSource = "manual"
    note: str | None = Field(default=None, max_length=200)


class GoalContributionOut(BaseModel):
    id: int
    goal_id: int
    amount: float
    contribution_date: str  # YYYY-MM-DD
    source: ContributionSource
    note: str | None

    @classmethod
    def from_model(cls, contribution: "GoalContribution") -> "GoalContributionOut":
        return cls(
            id=contribution.id,
            goal_id=contribution.goal_id,
            amount=contribution.amount_cents / 100,
            contribution_date=contribution.contribution_date.isoformat(),
            source=cast(ContributionSource, contribution.source),
            note=contribution.note,
        )


class AllocationItem(BaseModel):
    """One slider value: the goal and its monthly allocation in integer cents."""

    goal_id: int
    monthly_allocation_cents: int = Field(ge=0)


class AllocationsIn(BaseModel):
    allocations: list[AllocationItem]


class MilestoneItem(BaseModel):
    """A projected completion used by the Milestone Timeline."""

    goal_id: int
    name: str
    icon: str
    projected_date: str | None  # YYYY-MM-DD
    on_track: bool
    target: float


class AllocationsOut(BaseModel):
    monthly_surplus: float
    allocated_total: float
    unallocated_cushion: float
    timeline: list[MilestoneItem]


class RebalanceChange(BaseModel):
    goal_id: int
    name: str
    before: float
    after: float


class RebalanceOut(AllocationsOut):
    feasible: bool
    changes: list[RebalanceChange]
