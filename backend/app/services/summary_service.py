import datetime as dt
import math
from collections.abc import Iterable
from typing import cast

from sqlalchemy.orm import Session

from app.repositories import summary_repository, workspace_repository
from app.repositories.summary_repository import CategoryTotal, MonthTypeTotal
from app.schemas.category import CategoryType
from app.schemas.summary import (
    ActivityHeatmap,
    CashflowPoint,
    CashflowSeries,
    CategoryBreakdown,
    HeatmapDay,
    MonthlySummary,
    PeriodCategorySlice,
    PeriodDelta,
    PeriodDeltas,
    PeriodSummary,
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


# ---------- period summary ----------
def _delta(current: float, previous: float) -> PeriodDelta:
    diff = round(current - previous, 2)
    pct = None if previous == 0 else round(diff / previous * 100, 2)
    return PeriodDelta(diff=diff, pct=pct)


def _top_expense_slices(
    rows: Iterable[CategoryTotal], limit: int
) -> list[PeriodCategorySlice]:
    expenses = sorted(
        (r for r in rows if r.type == "expense"),
        key=lambda r: (-r.total_cents, r.name),
    )
    total = sum(r.total_cents for r in expenses)
    if total == 0:
        return []

    def slice_of(cents: int, category_id: int | None, name: str) -> PeriodCategorySlice:
        return PeriodCategorySlice(
            category_id=category_id,
            name=name,
            total=_major(cents),
            pct=round(cents / total * 100, 2),
        )

    top = [slice_of(r.total_cents, r.category_id, r.name) for r in expenses[:limit]]
    if len(expenses) > limit:
        rest = sum(r.total_cents for r in expenses[limit:])
        top.append(slice_of(rest, None, ""))
    return top


def build_period_summary(
    range_key: str,
    start: dt.date,
    end: dt.date,
    totals: dict[str, int],
    category_rows: Iterable[CategoryTotal],
    threshold_cents: int,
    prev_totals: dict[str, int],
) -> PeriodSummary:
    money_in = _major(totals.get("income", 0))
    money_out = _major(totals.get("expense", 0))
    left_over = round(money_in - money_out, 2)

    prev_in = _major(prev_totals.get("income", 0))
    prev_out = _major(prev_totals.get("expense", 0))

    savings_rate = None if money_in == 0 else round(left_over / money_in * 100, 2)

    return PeriodSummary(
        range=range_key,
        date_from=start.isoformat(),
        date_to=end.isoformat(),
        money_in=money_in,
        money_out=money_out,
        left_over=left_over,
        savings_rate_pct=savings_rate,
        threshold=_major(threshold_cents),
        prev_period_deltas=PeriodDeltas(
            money_in=_delta(money_in, prev_in),
            money_out=_delta(money_out, prev_out),
            left_over=_delta(left_over, round(prev_in - prev_out, 2)),
        ),
        by_category=_top_expense_slices(category_rows, 5),
    )


def period_summary(
    db: Session,
    range_key: str,
    today: dt.date,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> PeriodSummary:
    """KPI totals and category split for a range, compared to the prior period."""
    start, end = range_bounds(range_key, today, date_from, date_to)
    end_exclusive = end + dt.timedelta(days=1)
    # The previous period is the same number of days ending the day before this one.
    days = (end - start).days + 1
    prev_start = start - dt.timedelta(days=days)
    threshold_cents = workspace_repository.get_or_create(db).monthly_threshold_cents
    return build_period_summary(
        range_key,
        start,
        end,
        summary_repository.type_totals(db, start, end_exclusive),
        summary_repository.category_totals(db, start, end_exclusive),
        threshold_cents,
        summary_repository.type_totals(db, prev_start, start),
    )


# ---------- activity heatmap ----------
_HEATMAP_DEFAULT_DAYS = 90


def _quantile(sorted_values: list[int], q: float) -> float:
    """Linear-interpolation quantile of an already sorted, non-empty list."""
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    position = q * (len(sorted_values) - 1)
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(sorted_values[lower])
    frac = position - lower
    return sorted_values[lower] * (1 - frac) + sorted_values[upper] * frac


def _intensity(cents: int, thresholds: tuple[float, float, float]) -> int:
    """0 for a quiet day, else the first quartile band (1..4) the outflow falls in."""
    if cents <= 0:
        return 0
    for level, threshold in enumerate(thresholds, start=1):
        if cents <= threshold:
            return level
    return 4


def activity_heatmap(
    db: Session,
    date_from: dt.date | None,
    date_to: dt.date | None,
    today: dt.date,
) -> ActivityHeatmap:
    """Per-day inflow, outflow, event count and 0..4 intensity over a range."""
    end = date_to or today
    start = date_from or end - dt.timedelta(days=_HEATMAP_DEFAULT_DAYS - 1)

    by_day: dict[dt.date, list[int]] = {}
    for row in summary_repository.day_activity(db, start, end + dt.timedelta(days=1)):
        slot = by_day.setdefault(row.day, [0, 0, 0])
        slot[0 if row.type == "income" else 1] += row.total_cents
        slot[2] += row.event_count

    outflows = sorted(v[1] for v in by_day.values() if v[1] > 0)
    thresholds: tuple[float, float, float] = (
        (_quantile(outflows, 0.25), _quantile(outflows, 0.5), _quantile(outflows, 0.75))
        if outflows
        else (0.0, 0.0, 0.0)
    )

    days: list[HeatmapDay] = []
    cursor = start
    while cursor <= end:
        inflow, outflow, count = by_day.get(cursor, [0, 0, 0])
        days.append(
            HeatmapDay(
                date=cursor.isoformat(),
                inflow=_major(inflow),
                outflow=_major(outflow),
                event_count=count,
                intensity=_intensity(outflow, thresholds),
            )
        )
        cursor += dt.timedelta(days=1)

    return ActivityHeatmap(
        date_from=start.isoformat(),
        date_to=end.isoformat(),
        max_outflow=_major(max(outflows, default=0)),
        days=days,
    )
