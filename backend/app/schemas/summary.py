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
