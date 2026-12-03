from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

Reliability = Literal["low", "medium", "high"]
Method = Literal["empirical_quantile", "t_approximation"]
Horizon = Literal["1Y", "3Y", "5Y", "10Y", "Retirement"]


class ModelMetricsOut(BaseModel):
    mae: float
    rmse: float
    mape: float | None  # percent; None when every backtest actual was zero
    mape_excluded: int  # months left out of MAPE because the actual was zero
    mase: float | None  # MAE / naive(lag-1) MAE; None on a constant series
    wape: float  # percent; Σ|err| / Σ|actual|


class BacktestOut(BaseModel):
    per_model: dict[str, ModelMetricsOut]
    residuals_used: int  # backtest origins, i.e. residuals behind the bounds


class ForecastOut(BaseModel):
    """Amounts are in major units, like every other API response."""

    target_month: str  # YYYY-MM
    selected_model: str
    reliability: Reliability
    method: Method
    optimistic: float
    baseline: float
    conservative: float
    warning: str | None
    history_start: str  # YYYY-MM, the first month of the series
    history_months: int
    backtest: BacktestOut


# --------------------------------------------------------------------------- #
# Forecasting v2 (§4.5)
# --------------------------------------------------------------------------- #
class SeriesPointOut(BaseModel):
    date: str  # YYYY-MM-DD
    value: float


class ForecastPointOut(BaseModel):
    date: str  # YYYY-MM-DD
    mean: float
    ci80_low: float
    ci80_high: float
    ci95_low: float
    ci95_high: float


class ShortTermMetricsOut(BaseModel):
    """Walk-forward backtest telemetry for the daily cone (spec A).

    MASE and WAPE are the primary metrics; MAPE stays ``null`` for the net
    series because it changes sign, which makes percentage error meaningless.
    The central statistic is the *median* absolute error (with its IQR), not a
    mean, so a single rent/payroll spike cannot dominate the reported accuracy.
    """

    origins: int
    mase: float | None  # MAE / naive(lag-1) MAE; < 1 beats a random walk
    wape: float  # percent; Σ|err| / Σ|actual|
    mape: float | None  # percent; None whenever the series changes sign
    mape_excluded: int  # points left out of MAPE because the actual was ~0
    changes_sign: bool
    median_abs_error: float  # major units; robust central error
    abs_error_p25: float  # major units; 25th percentile of |error|
    abs_error_p75: float  # major units; 75th percentile of |error|


class ShortTermForecastOut(BaseModel):
    """90-day ARIMA/SARIMAX operating cashflow cone (§4.5.1)."""

    model: str
    order: list[int]
    seasonal_order: list[int] | None
    horizon_days: int
    seasonality: bool
    observed_series: list[SeriesPointOut]
    forecast_series: list[ForecastPointOut]
    projected_90d_net: float
    expected_inflow: float
    expected_outflow: float
    metrics: ShortTermMetricsOut | None
    aic: float | None
    pvalue: float | None
    generated_at: datetime
    warning: str | None


class LifeEventInput(BaseModel):
    """A life event supplied to the stateless simulation endpoints."""

    name: str
    icon: str = ""
    amount: float
    event_date: date
    is_enabled: bool = True


class WealthSimulateIn(BaseModel):
    monthly_savings: float = Field(ge=0)
    annual_return_pct: float
    inflation_pct: float = 0.0
    income_growth_pct: float = 0.0
    horizon: Horizon = "5Y"
    include_major_outflows: bool = True
    life_events: list[LifeEventInput] = Field(default_factory=list)
    milestone_targets: list[float] = Field(default_factory=list)
    starting_net_worth: float | None = None
    annual_expenses: float | None = None


class TrajectoryPointOut(BaseModel):
    date: str  # YYYY-MM-DD
    label: str  # YYYY-MM
    baseline: float
    conservative: float
    optimistic: float


class MilestoneCrossingOut(BaseModel):
    name: str
    date: str
    amount: float


class WealthSimulationOut(BaseModel):
    projected_net_worth: float
    projected_net_worth_conservative: float
    projected_net_worth_optimistic: float
    total_net_inflows: float
    compounded_growth: float
    monthly_contribution: float
    freedom_runway_years: float
    real_projected_net_worth: float
    horizon_months: int
    points: list[TrajectoryPointOut]
    milestones: list[MilestoneCrossingOut]


class MonteCarloIn(BaseModel):
    starting_net_worth: float | None = None
    monthly_savings: float = Field(default=0, ge=0)
    annual_return_pct: float = 7.0
    annual_vol_pct: float = Field(default=15.0, gt=0)
    inflation_pct: float = 2.5
    current_age: int = Field(default=40, ge=0, le=100)
    target_retirement_age: int = Field(default=58, ge=1, le=120)
    target_net_worth: float | None = None
    monthly_expenses: float | None = None
    liquid_reserves: float | None = None
    runs: int = Field(default=1000, ge=100, le=5000)
    seed: int = 42
    recession_shock: bool = True


class DistributionPointOut(BaseModel):
    year: int
    p10: float
    p50: float
    p90: float


class MonteCarloOut(BaseModel):
    """1,000-run stress test & resilience readout (§4.5.3)."""

    runs: int
    confidence_index_pct: float
    target_retirement_age: int
    recession_resilience_score: float
    recession_resilience_percentile: float
    emergency_coverage_months: float
    safe_floor_multiplier: float
    coverage_score: float
    safe_withdrawal_rate_pct: float
    swr_confidence_pct: float
    median_final: float
    p10_final: float
    p90_final: float
    distribution: list[DistributionPointOut]


class LifeEventOut(BaseModel):
    id: int
    scenario_id: int
    name: str
    icon: str
    amount: float
    event_date: date
    is_enabled: bool


class LifeEventIn(BaseModel):
    scenario_id: int
    name: str
    icon: str = ""
    amount: float
    event_date: date
    is_enabled: bool = True


class ScenarioIn(BaseModel):
    name: str
    monthly_savings: float = 0.0
    annual_return_pct: float = 7.0
    inflation_pct: float = 2.5
    income_growth_pct: float = 3.0
    horizon_years: int = Field(default=30, ge=1, le=60)
    include_major_outflows: bool = True
    is_baseline: bool = False


class ScenarioUpdate(BaseModel):
    name: str | None = None
    monthly_savings: float | None = None
    annual_return_pct: float | None = None
    inflation_pct: float | None = None
    income_growth_pct: float | None = None
    horizon_years: int | None = Field(default=None, ge=1, le=60)
    include_major_outflows: bool | None = None
    is_baseline: bool | None = None


class ScenarioOut(BaseModel):
    id: int
    name: str
    monthly_savings: float
    annual_return_pct: float
    inflation_pct: float
    income_growth_pct: float
    horizon_years: int
    include_major_outflows: bool
    is_baseline: bool
    created_at: datetime
    life_events: list[LifeEventOut]
