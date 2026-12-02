from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import WorkspaceSettings


def get_or_create(db: Session) -> WorkspaceSettings:
    """Return the singleton workspace row, creating the default on first use."""
    stmt = select(WorkspaceSettings).order_by(WorkspaceSettings.id).limit(1)
    ws = db.scalars(stmt).first()
    if ws is None:
        ws = WorkspaceSettings()
        db.add(ws)
        db.flush()
    return ws
