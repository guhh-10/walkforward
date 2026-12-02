import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import WorkspaceSettings
from app.repositories import workspace_repository
from app.schemas.workspace import WorkspaceOut, WorkspaceUpdate
from app.services.transaction_service import to_cents


def _load_layout(ws: WorkspaceSettings) -> dict[str, Any] | None:
    if ws.dashboard_layout_json is None:
        return None
    return json.loads(ws.dashboard_layout_json)


def _to_out(ws: WorkspaceSettings) -> WorkspaceOut:
    return WorkspaceOut.from_model(ws, _load_layout(ws))


def get_workspace(db: Session) -> WorkspaceOut:
    ws = workspace_repository.get_or_create(db)
    db.commit()
    return _to_out(ws)


def update_workspace(db: Session, data: WorkspaceUpdate) -> WorkspaceOut:
    ws = workspace_repository.get_or_create(db)

    if data.user_name is not None:
        ws.user_name = data.user_name
    if data.user_email is not None:
        ws.user_email = data.user_email
    if data.currency is not None:
        ws.currency = data.currency
    if data.locale is not None:
        ws.locale = data.locale
    if data.monthly_threshold is not None:
        ws.monthly_threshold_cents = to_cents(data.monthly_threshold)
    if data.monthly_surplus is not None:
        ws.monthly_surplus_cents = to_cents(data.monthly_surplus)
    if data.dashboard_layout is not None:
        ws.dashboard_layout_json = json.dumps(data.dashboard_layout)

    db.commit()
    db.refresh(ws)
    return _to_out(ws)
