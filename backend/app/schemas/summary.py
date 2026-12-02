from pydantic import BaseModel

from app.schemas.category import CategoryType


class CategoryBreakdown(BaseModel):
    category_id: int
    name: str
    type: CategoryType
    total: float
    pct: float  # share of the total for this category's type, 0-100


class MonthlySummary(BaseModel):
    month: str  # YYYY-MM
    income: float
    expense: float
    net: float
    by_category: list[CategoryBreakdown]


class TrendPoint(BaseModel):
    month: str  # YYYY-MM
    income: float
    expense: float
    net: float


class CashflowPoint(BaseModel):
    date: str  # YYYY-MM-DD bucket start
    money_in: float
    money_out: float
    net: float  # money_in - money_out for the bucket
    cumulative_net: float  # running net from the range start


class CashflowSeries(BaseModel):
    bucket: str  # "day" | "week"
    date_from: str  # YYYY-MM-DD
    date_to: str  # YYYY-MM-DD
    total_in: float
    total_out: float
    total_net: float
    points: list[CashflowPoint]


class PeriodDelta(BaseModel):
    """Change of a metric against the previous equal-length period."""

    diff: float
    pct: float | None  # null when the previous value was zero


class PeriodDeltas(BaseModel):
    money_in: PeriodDelta
    money_out: PeriodDelta
    left_over: PeriodDelta


class PeriodCategorySlice(BaseModel):
    """One wedge of the "Where Money Went" split; `category_id` is null for Other."""

    category_id: int | None
    name: str
    total: float
    pct: float


class PeriodSummary(BaseModel):
    range: str
    date_from: str  # YYYY-MM-DD
    date_to: str  # YYYY-MM-DD
    money_in: float
    money_out: float
    left_over: float
    savings_rate_pct: float | None  # null when there was no income
    threshold: float  # workspace monthly spending threshold, major units
    prev_period_deltas: PeriodDeltas
    by_category: list[PeriodCategorySlice]  # top 5 expense categories + Other


class HeatmapDay(BaseModel):
    date: str  # YYYY-MM-DD
    inflow: float
    outflow: float
    event_count: int
    intensity: int  # 0 (no activity) .. 4 (busiest quartile)


class ActivityHeatmap(BaseModel):
    date_from: str  # YYYY-MM-DD
    date_to: str  # YYYY-MM-DD
    max_outflow: float
    days: list[HeatmapDay]
