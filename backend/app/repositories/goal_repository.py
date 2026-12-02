from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Goal


def list_active(db: Session) -> list[Goal]:
    """Every non-archived goal, soonest target date first (undated last)."""
    stmt = (
        select(Goal)
        .where(Goal.is_archived.is_(False))
        .order_by(Goal.target_date.is_(None), Goal.target_date, Goal.id)
    )
    return list(db.scalars(stmt))
