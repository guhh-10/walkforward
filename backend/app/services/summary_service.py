import datetime as dt
from collections.abc import Iterable
from typing import cast

from sqlalchemy.orm import Session

from app.repositories import summary_repository
from app.repositories.summary_repository import CategoryTotal, MonthTypeTotal
from app.schemas.category import CategoryType
from app.schemas.summary import (
    CashflowPoint,
    CashflowSeries,
    CategoryBreakdown,
    MonthlySummary,
    TrendPoint,
)


# ---------- pure helpers (no DB) ----------
def month_bounds(month: str) -> tuple[dt.date, dt.date]:
    """'2026-10' -> (2026-10-01, 2026-11-01); the end bound is exclusive."""
    year_s, month_s = month.split("-")
    year, mon = int(year_s), int(month_s)
    start = dt.date(year, mon, 1)
    end = dt.date(year + 1, 1, 1) if mon == 12 else dt.date(year, mon + 1, 1)
    return start, end


def months_ending_at(today: dt.date, n: int) -> list[str]:
    """The n calendar months ending at today's month, oldest first."""
    year, mon = today.year, today.month
    months: list[str] = []
    for _ in range(n):
        months.append(f"{year:04d}-{mon:02d}")
        mon -= 1
        if mon == 0:
            mon, year = 12, year - 1
    return months[::-1]


def _major(cents: int) -> float:
    return cents / 100


def build_monthly_summary(month: str, rows: Iterable[CategoryTotal]) -> MonthlySummary:
    items = list(rows)
    type_totals = {"income": 0, "expense": 0}
    for row in items:
        type_totals[row.type] += row.total_cents

    breakdown = [
        CategoryBreakdown(
            category_id=row.category_id,
            name=row.name,
            type=cast(CategoryType, row.type),
            total=_major(row.total_cents),
            pct=round(row.total_cents / type_totals[row.type] * 100, 2),
        )
        for row in sorted(
            items, key=lambda r: (r.type != "income", -r.total_cents, r.name)
        )
    ]
    income, expense = type_totals["income"], type_totals["expense"]
    return MonthlySummary(
        month=month,
        income=_major(income),
        expense=_major(expense),
        net=_major(income - expense),
        by_category=breakdown,
    )


def build_trends(months: list[str], rows: Iterable[MonthTypeTotal]) -> list[TrendPoint]:
    """One point per requested month; months without transactions are zeros."""
    sums: dict[tuple[str, str], int] = {(r.month, r.type): r.total_cents for r in rows}
    points: list[TrendPoint] = []
    for month in months:
        income = sums.get((month, "income"), 0)
        expense = sums.get((month, "expense"), 0)
        points.append(
            TrendPoint(
                month=month,
                income=_major(income),
                expense=_major(expense),
                net=_major(income - expense),
            )
        )
    return points


# ---------- DB-backed entry points ----------
def monthly_summary(db: Session, month: str) -> MonthlySummary:
    start, end = month_bounds(month)
    return build_monthly_summary(
        month, summary_repository.category_totals(db, start, end)
    )


def trends(db: Session, months: int, today: dt.date) -> list[TrendPoint]:
    labels = months_ending_at(today, months)
    start, _ = month_bounds(labels[0])
    _, end = month_bounds(labels[-1])
    return build_trends(labels, summary_repository.month_type_totals(db, start, end))


_RANGE_DAYS = {"7D": 7, "30D": 30, "90D": 90, "1Y": 365}


def range_bounds(
    range_key: str,
    today: dt.date,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> tuple[dt.date, dt.date]:
    """Resolve a named range (or explicit bounds) to an inclusive [start, end]."""
    end = date_to or today
    if date_from is not None:
        return date_from, end
    if range_key == "YTD":
        return dt.date(end.year, 1, 1), end
    days = _RANGE_DAYS.get(range_key, 30)
    return end - dt.timedelta(days=days - 1), end


def _bucket_start(day: dt.date, bucket: str) -> dt.date:
    """Week buckets start on Monday; day buckets are their own start."""
    if bucket == "week":
        return day - dt.timedelta(days=day.weekday())
    return day


def cashflow(
    db: Session,
    range_key: str,
    bucket: str,
    today: dt.date,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> CashflowSeries:
    start, end = range_bounds(range_key, today, date_from, date_to)
    rows = summary_repository.date_type_totals(db, start, end + dt.timedelta(days=1))

    sums: dict[dt.date, list[int]] = {}
    for row in rows:
        key = _bucket_start(row.day, bucket)
        pair = sums.setdefault(key, [0, 0])
        pair[0 if row.type == "income" else 1] += row.total_cents

    step = dt.timedelta(days=7 if bucket == "week" else 1)
    points: list[CashflowPoint] = []
    cursor = _bucket_start(start, bucket)
    cumulative = 0
    while cursor <= end:
        money_in, money_out = sums.get(cursor, [0, 0])
        net = money_in - money_out
        cumulative += net
        points.append(
            CashflowPoint(
                date=cursor.isoformat(),
                money_in=_major(money_in),
                money_out=_major(money_out),
                net=_major(net),
                cumulative_net=_major(cumulative),
            )
        )
        cursor += step

    total_in = sum(p.money_in for p in points)
    total_out = sum(p.money_out for p in points)
    return CashflowSeries(
        bucket=bucket,
        date_from=start.isoformat(),
        date_to=end.isoformat(),
        total_in=round(total_in, 2),
        total_out=round(total_out, 2),
        total_net=round(total_in - total_out, 2),
        points=points,
    )
