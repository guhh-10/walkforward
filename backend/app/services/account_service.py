from sqlalchemy.orm import Session

from app.models import Account
from app.repositories import account_repository
from app.schemas.account import AccountIn, AccountUpdate
from app.services.errors import ConflictError, NotFoundError
from app.services.transaction_service import to_cents


def list_accounts(db: Session, include_inactive: bool = True) -> list[Account]:
    return account_repository.list_all(db, include_inactive)


def get_account(db: Session, account_id: int) -> Account:
    account = account_repository.get_by_id(db, account_id)
    if account is None:
        raise NotFoundError("ACCOUNT_NOT_FOUND", f"Account {account_id} not found.")
    return account


def create_account(db: Session, data: AccountIn) -> Account:
    duplicate = ConflictError(
        "ACCOUNT_EXISTS", f"An account named '{data.name}' already exists."
    )
    if account_repository.find_by_name(db, data.name):
        raise duplicate
    account = Account(
        name=data.name,
        institution=data.institution,
        account_type=data.account_type,
        mask_last4=data.mask_last4,
        balance_cents=to_cents(data.balance),
        apy_bps=data.apy_bps,
        is_active=data.is_active,
    )
    account_repository.add(db, account)
    db.commit()
    db.refresh(account)
    return account


def update_account(db: Session, account_id: int, data: AccountUpdate) -> Account:
    account = get_account(db, account_id)

    if data.name is not None:
        account.name = data.name
    if data.institution is not None:
        account.institution = data.institution
    if data.account_type is not None:
        account.account_type = data.account_type
    if data.mask_last4 is not None:
        account.mask_last4 = data.mask_last4
    if data.balance is not None:
        account.balance_cents = to_cents(data.balance)
    if data.apy_bps is not None:
        account.apy_bps = data.apy_bps
    if data.is_active is not None:
        account.is_active = data.is_active

    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, account_id: int) -> None:
    account = get_account(db, account_id)
    n_txns = account_repository.count_transactions(db, account_id)
    if n_txns:
        raise ConflictError(
            "ACCOUNT_IN_USE",
            f"Account '{account.name}' holds {n_txns} transaction(s). "
            "Reassign or remove them first.",
        )
    account_repository.delete(db, account)
    db.commit()
