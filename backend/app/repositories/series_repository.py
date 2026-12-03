import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Transaction


def first_transaction_date(db: Session) -> dt.date | None:
    """The logging anchor: the earliest transaction of any type."""
    return db.scalar(select(func.min(Transaction.txn_date)))


def expense_totals_by_month(db: Session) -> dict[str, int]:
    """Expense cents per calendar month ('YYYY-MM'). Reads amounts and dates only."""
    month = func.strftime("%Y-%m", Transaction.txn_date)
    stmt = (
        select(month, func.sum(Transaction.amount_cents))
        .where(Transaction.type == "expense")
        .group_by(month)
    )
    return {m: int(total) for m, total in db.execute(stmt)}


def income_expense_totals_by_day(
    db: Session,
) -> tuple[dict[dt.date, int], dict[dt.date, int]]:
    """(income, expense) cents keyed by calendar day. Amounts and dates only."""
    day = Transaction.txn_date

    def _totals(kind: str) -> dict[dt.date, int]:
        stmt = (
            select(day, func.sum(Transaction.amount_cents))
            .where(Transaction.type == kind)
            .group_by(day)
        )
        return {d: int(total) for d, total in db.execute(stmt)}

    return _totals("income"), _totals("expense")
