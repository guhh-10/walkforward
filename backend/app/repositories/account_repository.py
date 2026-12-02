from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, Transaction


def get_by_id(db: Session, account_id: int) -> Account | None:
    return db.get(Account, account_id)


def list_all(db: Session, include_inactive: bool = True) -> list[Account]:
    stmt = select(Account).order_by(Account.account_type, Account.name)
    if not include_inactive:
        stmt = stmt.where(Account.is_active.is_(True))
    return list(db.scalars(stmt))


def find_by_name(db: Session, name: str) -> Account | None:
    stmt = select(Account).where(func.lower(Account.name) == name.lower())
    return db.scalars(stmt).first()


def add(db: Session, account: Account) -> Account:
    db.add(account)
    db.flush()
    return account


def delete(db: Session, account: Account) -> None:
    db.delete(account)
    db.flush()


def count_transactions(db: Session, account_id: int) -> int:
    stmt = select(func.count(Transaction.id)).where(
        Transaction.account_id == account_id
    )
    return db.scalar(stmt) or 0
