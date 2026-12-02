from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.goal import GoalsPreview
from app.services import goal_service

router = APIRouter(prefix="/api/goals", tags=["goals"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/preview", response_model=GoalsPreview)
def goals_preview(db: DbSession) -> GoalsPreview:
    """Read-only goal preview for the Dashboard; planning endpoints come later."""
    return goal_service.preview(db)
