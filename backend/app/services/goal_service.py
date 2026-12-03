import calendar
import datetime as dt
from typing import cast

from sqlalchemy.orm import Session

from app.models import Goal, GoalContribution
from app.repositories import account_repository, goal_repository, workspace_repository
from app.schemas.goal import (
    AllocationItem,
    AllocationsIn,
    AllocationsOut,
    GoalContributionIn,
    GoalContributionOut,
    GoalIn,
    GoalOut,
    GoalPreviewItem,
    GoalsOut,
    GoalsPreview,
    GoalUpdate,
    HorizonType,
    MilestoneItem,
    NextMilestone,
    RebalanceChange,
    RebalanceOut,
)
from app.services.errors import NotFoundError, ValidationDomainError
from app.services.transaction_service import to_cents


# --------------------------------------------------------------------------- #
# Pacing math (§4.4)
# --------------------------------------------------------------------------- #
def _add_months(start: dt.date, months: int) -> dt.date:
    """Add whole months, clamping the day to the target month's length."""
    index = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return dt.date(year, month, day)


def _months_remaining(goal: Goal, today: dt.date) -> int | None:
    """Whole months from `today` to the target date; 0 when none/overdue."""
    target = goal.target_date
    if target is None:
        return None
    raw = (target.year - today.year) * 12 + (target.month - today.month)
    return max(raw, 0)


def _required_cents(goal: Goal, today: dt.date) -> int:
    """`(target - current) / months_remaining`, rounded up; 0 without a deadline."""
    remaining = max(goal.target_cents - goal.current_cents, 0)
    months = _months_remaining(goal, today)
    if remaining == 0 or months is None:
        return 0
    if months <= 0:
        return remaining
    return -(-remaining // months)  # ceil division


# A projection further out than this is treated as "never at the current pace".
_MAX_PROJECTION_MONTHS = 1200  # 100 years


def _projected_completion(goal: Goal, today: dt.date) -> dt.date | None:
    """`today + ceil(remaining / max(monthly_allocation, 1))` months.

    Returns None when nothing is allocated, or when the projection would land
    absurdly far out (a goal that will never complete at the current pace).
    """
    remaining = max(goal.target_cents - goal.current_cents, 0)
    if remaining <= 0:
        return today
    if goal.monthly_allocation_cents <= 0:
        return None
    months = -(-remaining // goal.monthly_allocation_cents)
    if months > _MAX_PROJECTION_MONTHS:
        return None
    return _add_months(today, months)


def _goal_out(goal: Goal, today: dt.date) -> GoalOut:
    if goal.target_cents:
        pct = round(goal.current_cents / goal.target_cents * 100, 2)
    else:
        pct = 0.0
    required = _required_cents(goal, today)
    delta = goal.monthly_allocation_cents - required
    projected = _projected_completion(goal, today)
    return GoalOut(
        id=goal.id,
        name=goal.name,
        icon=goal.icon,
        horizon_type=cast(HorizonType, goal.horizon_type),
        current=goal.current_cents / 100,
        target=goal.target_cents / 100,
        pct=pct,
        monthly_allocation=goal.monthly_allocation_cents / 100,
        target_date=goal.target_date.isoformat() if goal.target_date else None,
        account_id=goal.account_id,
        is_archived=goal.is_archived,
        created_at=goal.created_at,
        months_remaining=_months_remaining(goal, today),
        required_monthly=required / 100,
        pacing_delta=delta / 100,
        projected_completion_date=projected.isoformat() if projected else None,
        on_track=delta >= 0,
    )


def _milestones(goals: list[Goal], today: dt.date) -> list[MilestoneItem]:
    milestones = []
    for goal in goals:
        projected = _projected_completion(goal, today)
        milestones.append(
            MilestoneItem(
                goal_id=goal.id,
                name=goal.name,
                icon=goal.icon,
                projected_date=projected.isoformat() if projected else None,
                on_track=goal.monthly_allocation_cents >= _required_cents(goal, today),
                target=goal.target_cents / 100,
            )
        )
    return milestones


def _next_milestone(goals: list[Goal], today: dt.date) -> NextMilestone | None:
    dated = [
        (goal, _projected_completion(goal, today))
        for goal in goals
        if goal.target_cents - goal.current_cents > 0
    ]
    dated = [(goal, when) for goal, when in dated if when is not None]
    if not dated:
        return None
    goal, when = min(dated, key=lambda entry: (entry[1], entry[0].id))
    return NextMilestone(
        goal_id=goal.id,
        name=goal.name,
        icon=goal.icon,
        projected_date=when.isoformat(),
        remaining=(goal.target_cents - goal.current_cents) / 100,
    )


# --------------------------------------------------------------------------- #
# Read
# --------------------------------------------------------------------------- #
def preview(db: Session) -> GoalsPreview:
    """The Dashboard's 3-card goal preview."""
    active = goal_repository.list_active(db)
    items = [GoalPreviewItem.from_model(goal) for goal in active]
    total_current = sum(item.current for item in items)
    total_target = sum(item.target for item in items)
    funded_pct = round(total_current / total_target * 100, 2) if total_target else 0.0
    return GoalsPreview(items=items, total_count=len(items), funded_pct=funded_pct)


def list_goals(db: Session) -> GoalsOut:
    """The Goals page: KPI summary plus every active goal with pacing."""
    active = goal_repository.list_active(db)
    today = dt.date.today()
    goals = [_goal_out(goal, today) for goal in active]

    total_target = sum(g.target for g in goals)
    total_current = sum(g.current for g in goals)
    funded_pct = round(total_current / total_target * 100, 2) if total_target else 0.0
    return GoalsOut(
        total_target_capital=total_target,
        currently_funded=total_current,
        funded_pct=funded_pct,
        monthly_allocation_total=sum(g.monthly_allocation for g in goals),
        on_track_count=sum(1 for g in goals if g.on_track),
        total_count=len(goals),
        next_milestone=_next_milestone(active, today),
        goals=goals,
    )


def get_goal(db: Session, goal_id: int) -> GoalOut:
    return _goal_out(_load(db, goal_id), dt.date.today())


def _load(db: Session, goal_id: int) -> Goal:
    goal = goal_repository.get_by_id(db, goal_id)
    if goal is None:
        raise NotFoundError("GOAL_NOT_FOUND", f"Goal {goal_id} not found.")
    return goal


def _validate_account(db: Session, account_id: int | None) -> None:
    if account_id is not None and account_repository.get_by_id(db, account_id) is None:
        raise ValidationDomainError(
            "ACCOUNT_NOT_FOUND", f"Account {account_id} does not exist."
        )


# --------------------------------------------------------------------------- #
# CRUD
# --------------------------------------------------------------------------- #
def create_goal(db: Session, data: GoalIn) -> GoalOut:
    _validate_account(db, data.account_id)
    goal = Goal(
        name=data.name,
        icon=data.icon,
        horizon_type=data.horizon_type,
        target_cents=to_cents(data.target),
        current_cents=to_cents(data.current),
        monthly_allocation_cents=to_cents(data.monthly_allocation),
        target_date=data.target_date,
        account_id=data.account_id,
    )
    goal_repository.add(db, goal)
    db.commit()
    db.refresh(goal)
    return _goal_out(goal, dt.date.today())


def update_goal(db: Session, goal_id: int, data: GoalUpdate) -> GoalOut:
    goal = _load(db, goal_id)

    if data.name is not None:
        goal.name = data.name
    if data.icon is not None:
        goal.icon = data.icon
    if data.horizon_type is not None:
        goal.horizon_type = data.horizon_type
    if data.target is not None:
        goal.target_cents = to_cents(data.target)
    if data.current is not None:
        goal.current_cents = to_cents(data.current)
    if data.monthly_allocation is not None:
        goal.monthly_allocation_cents = to_cents(data.monthly_allocation)
    if data.target_date is not None:
        goal.target_date = data.target_date
    if data.account_id is not None:
        _validate_account(db, data.account_id)
        goal.account_id = data.account_id
    if data.is_archived is not None:
        goal.is_archived = data.is_archived

    db.commit()
    db.refresh(goal)
    return _goal_out(goal, dt.date.today())


def delete_goal(db: Session, goal_id: int) -> None:
    goal = _load(db, goal_id)
    goal_repository.delete(db, goal)
    db.commit()


# --------------------------------------------------------------------------- #
# Contributions
# --------------------------------------------------------------------------- #
def add_contribution(
    db: Session, goal_id: int, data: GoalContributionIn
) -> GoalContributionOut:
    goal = _load(db, goal_id)
    cents = to_cents(data.amount)
    contribution = GoalContribution(
        goal_id=goal_id,
        amount_cents=cents,
        contribution_date=data.contribution_date,
        source=data.source,
        note=data.note,
    )
    goal_repository.add_contribution(db, contribution)
    goal.current_cents += cents
    db.commit()
    db.refresh(contribution)
    return GoalContributionOut.from_model(contribution)


def list_contributions(db: Session, goal_id: int) -> list[GoalContributionOut]:
    _load(db, goal_id)
    return [
        GoalContributionOut.from_model(c)
        for c in goal_repository.list_contributions(db, goal_id)
    ]


# --------------------------------------------------------------------------- #
# Allocations & rebalance
# --------------------------------------------------------------------------- #
def _surplus_cents(db: Session) -> int:
    ws = workspace_repository.get_or_create(db)
    return ws.monthly_surplus_cents


def _allocations_out(db: Session, surplus_cents: int, today: dt.date) -> AllocationsOut:
    active = goal_repository.list_active(db)
    allocated_cents = sum(g.monthly_allocation_cents for g in active)
    return AllocationsOut(
        monthly_surplus=surplus_cents / 100,
        allocated_total=allocated_cents / 100,
        unallocated_cushion=max(surplus_cents - allocated_cents, 0) / 100,
        timeline=_milestones(active, today),
    )


def _apply_allocations(
    db: Session, items: list[AllocationItem], surplus_cents: int
) -> None:
    resolved: list[tuple[Goal, int]] = []
    total = 0
    for item in items:
        goal = _load(db, item.goal_id)  # 404 before validating the surplus total
        resolved.append((goal, item.monthly_allocation_cents))
        total += item.monthly_allocation_cents
    if total > surplus_cents:
        raise ValidationDomainError(
            "OVER_ALLOCATED",
            f"Allocations total {total / 100:.2f} but the monthly surplus is "
            f"{surplus_cents / 100:.2f}.",
        )
    for goal, cents in resolved:
        goal.monthly_allocation_cents = cents


def set_allocations(db: Session, data: AllocationsIn) -> AllocationsOut:
    """Atomically persist every slider value (§4.4 `PUT /api/goals/allocations`)."""
    surplus_cents = _surplus_cents(db)
    _apply_allocations(db, data.allocations, surplus_cents)
    db.commit()
    return _allocations_out(db, surplus_cents, dt.date.today())


def rebalance(db: Session) -> RebalanceOut:
    """Auto-Rebalance Solver: move surplus pacing from over-funded goals to
    behind-schedule ones, conserving the total allocation."""
    surplus_cents = _surplus_cents(db)
    today = dt.date.today()
    active = goal_repository.list_active(db)

    behind: list[tuple[Goal, int]] = []
    donors: list[tuple[Goal, int]] = []
    for goal in active:
        if goal.target_date is None:
            continue  # no deadline: neither behind nor a donor
        delta = goal.monthly_allocation_cents - _required_cents(goal, today)
        if delta < 0:
            behind.append((goal, -delta))
        elif delta > 0:
            donors.append((goal, delta))

    behind.sort(key=lambda entry: (-entry[1], entry[0].id))
    donors.sort(key=lambda entry: (-entry[1], entry[0].id))

    total_shortfall = sum(shortfall for _, shortfall in behind)
    total_cushion = sum(cushion for _, cushion in donors)

    new_alloc = {goal.id: goal.monthly_allocation_cents for goal in active}
    cushion = {goal.id: value for goal, value in donors}
    for goal, shortfall in behind:
        need = shortfall
        for donor, _ in donors:
            if need <= 0:
                break
            available = cushion[donor.id]
            take = min(need, available)
            if take <= 0:
                continue
            cushion[donor.id] -= take
            new_alloc[goal.id] += take
            new_alloc[donor.id] -= take
            need -= take

    changes: list[RebalanceChange] = []
    for goal in active:
        before = goal.monthly_allocation_cents
        after = new_alloc[goal.id]
        if after != before:
            changes.append(
                RebalanceChange(
                    goal_id=goal.id,
                    name=goal.name,
                    before=before / 100,
                    after=after / 100,
                )
            )
            goal.monthly_allocation_cents = after

    if changes:
        db.commit()

    base = _allocations_out(db, surplus_cents, today)
    return RebalanceOut(
        **base.model_dump(),
        feasible=total_shortfall <= total_cushion,
        changes=changes,
    )
