from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.investment import InvestmentsPreview
from app.services import investment_service

router = APIRouter(prefix="/api/investments", tags=["investments"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/preview", response_model=InvestmentsPreview)
def investments_preview(db: DbSession) -> InvestmentsPreview:
    """Read-only movers + watchlist preview for the Dashboard; full domain later."""
    return investment_service.preview(db)
