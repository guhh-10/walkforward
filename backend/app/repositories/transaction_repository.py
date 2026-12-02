import datetime as dt
from dataclasses import dataclass, field
from typing import Any, TypeVar

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Classification, Transaction


def _load_options() -> tuple[Any, ...]:
    classification = joinedload(Transaction.classification)
    return (
        joinedload(Transaction.category),
        joinedload(Transaction.account),
        classification.joinedload(Classification.predicted_category),
        classification.joinedload(Classification.model_version),
    )


_S = TypeVar("_S", bound=Select[Any])

SORT_COLUMNS = {
    "date": Transaction.txn_date,
    "amount": Transaction.amount_cents,
}


@dataclass(frozen=True)
class TransactionFilters:
    date_from: dt.date | None = None
    date_to: dt.date | None = None
    type: str | None = None
    category_id: int | None = None
    q: str | None = None
    # ML review status of the classification (PREDICTED/CONFIRMED/...).
    status: str | None = None
    # Settlement state stored on the transaction (CLEARED/PENDING).
    settlement_status: str | None = None
    account_ids: tuple[int, ...] = field(default_factory=tuple)
    sort_by: str = "date"
    sort_dir: str = "desc"


def _apply_filters(stmt: _S, f: TransactionFilters) -> _S:
    if f.date_from is not None:
        stmt = stmt.where(Transaction.txn_date >= f.date_from)
    if f.date_to is not None:
        stmt = stmt.where(Transaction.txn_date <= f.date_to)
    if f.type is not None:
        stmt = stmt.where(Transaction.type == f.type)
    if f.category_id is not None:
        stmt = stmt.where(Transaction.category_id == f.category_id)
    if f.q:
        stmt = stmt.where(Transaction.description.icontains(f.q, autoescape=True))
    if f.status is not None:
        has_status = Transaction.classification.has(Classification.status == f.status)
        stmt = stmt.where(has_status)
    if f.settlement_status is not None:
        stmt = stmt.where(Transaction.status == f.settlement_status)
    if f.account_ids:
        stmt = stmt.where(Transaction.account_id.in_(f.account_ids))
    return stmt


def _order_by(f: TransactionFilters) -> list[Any]:
    column = SORT_COLUMNS.get(f.sort_by, Transaction.txn_date)
    direction = column.asc() if f.sort_dir == "asc" else column.desc()
    # ``id`` breaks ties so pagination is stable across equal sort keys.
    return [direction, Transaction.id.desc()]


def add(db: Session, txn: Transaction) -> Transaction:
    db.add(txn)
    db.flush()
    return txn


def get(db: Session, txn_id: int) -> Transaction | None:
    stmt = select(Transaction).options(*_load_options()).where(Transaction.id == txn_id)
    return db.scalars(stmt).unique().one_or_none()


def list_page(
    db: Session, filters: TransactionFilters, page: int, page_size: int
) -> tuple[list[Transaction], int]:
    total = db.scalar(_apply_filters(select(func.count(Transaction.id)), filters)) or 0
    stmt = (
        _apply_filters(select(Transaction), filters)
        .options(*_load_options())
        .order_by(*_order_by(filters))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.scalars(stmt).unique()), total


def list_all(db: Session, filters: TransactionFilters) -> list[Transaction]:
    """Every matching transaction (for CSV export), honouring the sort order."""
    stmt = (
        _apply_filters(select(Transaction), filters)
        .options(*_load_options())
        .order_by(*_order_by(filters))
    )
    return list(db.scalars(stmt).unique())


def delete(db: Session, txn: Transaction) -> None:
    db.delete(txn)
    db.flush()
