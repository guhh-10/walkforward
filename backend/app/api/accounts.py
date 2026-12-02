from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.schemas.account import AccountIn, AccountOut, AccountUpdate
from app.services import account_service

router = APIRouter(prefix="/api/accounts", tags=["accounts"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AccountOut])
def list_accounts(
    db: DbSession,
    include_inactive: bool = True,
) -> list[AccountOut]:
    accounts = account_service.list_accounts(db, include_inactive)
    return [AccountOut.from_model(a) for a in accounts]


@router.post("", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def create_account(body: AccountIn, db: DbSession) -> AccountOut:
    return AccountOut.from_model(account_service.create_account(db, body))


@router.get("/{account_id}", response_model=AccountOut)
def get_account(account_id: int, db: DbSession) -> AccountOut:
    return AccountOut.from_model(account_service.get_account(db, account_id))


@router.patch("/{account_id}", response_model=AccountOut)
def update_account(account_id: int, body: AccountUpdate, db: DbSession) -> AccountOut:
    return AccountOut.from_model(account_service.update_account(db, account_id, body))


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(account_id: int, db: DbSession) -> Response:
    account_service.delete_account(db, account_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
