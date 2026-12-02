from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.workspace import WorkspaceOut, WorkspaceUpdate
from app.services import workspace_service

router = APIRouter(prefix="/api/workspace", tags=["workspace"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=WorkspaceOut)
def get_workspace(db: DbSession) -> WorkspaceOut:
    return workspace_service.get_workspace(db)


@router.patch("", response_model=WorkspaceOut)
def update_workspace(body: WorkspaceUpdate, db: DbSession) -> WorkspaceOut:
    return workspace_service.update_workspace(db, body)
