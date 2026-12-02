from sqlalchemy.orm import Session

from app.repositories import goal_repository
from app.schemas.goal import GoalPreviewItem, GoalsPreview


def preview(db: Session) -> GoalsPreview:
    """The Dashboard's 3-card goal preview; full planning lands in a later phase."""
    active = goal_repository.list_active(db)
    items = [GoalPreviewItem.from_model(goal) for goal in active]
    total_current = sum(item.current for item in items)
    total_target = sum(item.target for item in items)
    funded_pct = round(total_current / total_target * 100, 2) if total_target else 0.0
    return GoalsPreview(items=items, total_count=len(items), funded_pct=funded_pct)
