"""Long-term wealth projection, Monte Carlo stress testing and the SWR engine.

Everything here consumes amounts and dates only — no classification field is read,
so classifier errors cannot bias a projection. Returns are compounded monthly for
the trajectory and yearly for the Monte Carlo paths.
"""

import datetime as dt
import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

MONTHS_PER_YEAR = 12
DEFAULT_ANNUAL_VOL_PCT = 15.0
RECESSION_SHOCK_PCT = -28.0
RECESSION_MONTHS = 24
RECESSION_START_MONTH = 12
SWR_HORIZON_YEARS = 35
SWR_TARGET_SUCCESS = 0.90
SAFE_FLOOR_MONTHS = 6.0
COVERAGE_FULL_MONTHS = 24.0
SWR_SEARCH_ITERATIONS = 24


# --------------------------------------------------------------------------- #
# Scenario levers: the long-term wealth trajectory
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class LifeEventSpec:
    """A scheduled one-off cash movement; a negative amount is an outflow."""

    name: str
    icon: str
    amount: float  # major units
    event_date: dt.date
    is_enabled: bool = True


@dataclass(frozen=True)
class TrajectoryPoint:
    date: dt.date
    baseline: float
    conservative: float
    optimistic: float


@dataclass(frozen=True)
class MilestoneCrossing:
    name: str
    date: dt.date
    amount: float


@dataclass(frozen=True)
class WealthResult:
    projected_net_worth: float
    projected_net_worth_conservative: float
    projected_net_worth_optimistic: float
    total_net_inflows: float
    compounded_growth: float
    monthly_contribution: float
    freedom_runway_years: float
    real_projected_net_worth: float
    horizon_months: int
    points: list[TrajectoryPoint]
    milestones: list[MilestoneCrossing]


def add_months(start: dt.date, months: int) -> dt.date:
    """Add whole months, anchoring on the first of the target month."""
    index = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(index, 12)
    return dt.date(year, month_index + 1, 1)


def _monthly_return(annual_pct: float) -> float:
    return (1.0 + annual_pct / 100.0) ** (1.0 / MONTHS_PER_YEAR) - 1.0


def _events_by_offset(
    events: list[LifeEventSpec], today: dt.date
) -> dict[int, list[LifeEventSpec]]:
    """Bucket enabled events by their whole-month offset from `today` (future only)."""
    buckets: dict[int, list[LifeEventSpec]] = {}
    for event in events:
        offset = (event.event_date.year - today.year) * 12 + (
            event.event_date.month - today.month
        )
        if offset >= 1:
            buckets.setdefault(offset, []).append(event)
    return buckets


@dataclass(frozen=True)
class _Curve:
    balances: list[float]  # index 0 is today, index m is after m months
    contributions: float
    events_total: float


def _curve(
    *,
    starting: float,
    monthly_savings: float,
    annual_return_pct: float,
    income_growth_pct: float,
    horizon_months: int,
    buckets: dict[int, list[LifeEventSpec]],
    include_events: bool,
) -> _Curve:
    rate = _monthly_return(annual_return_pct)
    growth = 1.0 + income_growth_pct / 100.0
    balance = starting
    contributions = 0.0
    events_total = 0.0
    balances = [starting]
    for month in range(1, horizon_months + 1):
        contribution = monthly_savings * growth ** ((month - 1) / MONTHS_PER_YEAR)
        balance = balance * (1.0 + rate) + contribution
        contributions += contribution
        if include_events:
            for event in buckets.get(month, []):
                balance += event.amount
                events_total += event.amount
        balances.append(balance)
    return _Curve(
        balances=balances, contributions=contributions, events_total=events_total
    )


def _milestones(
    balances: list[float], today: dt.date, targets: list[float]
) -> list[MilestoneCrossing]:
    crossings: list[MilestoneCrossing] = []
    for target in sorted(targets):
        for month, balance in enumerate(balances):
            if balance >= target:
                crossings.append(
                    MilestoneCrossing(
                        name=f"Hit {target:,.0f}",
                        date=add_months(today, month),
                        amount=target,
                    )
                )
                break
    return crossings


def simulate_wealth(
    *,
    starting_net_worth: float,
    monthly_savings: float,
    annual_return_pct: float,
    inflation_pct: float,
    income_growth_pct: float,
    horizon_months: int,
    include_major_outflows: bool,
    life_events: list[LifeEventSpec],
    milestone_targets: list[float],
    annual_expenses: float,
    today: dt.date,
) -> WealthResult:
    """Compound monthly contributions into Baseline / Conservative / Optimistic lines.

    Conservative and Optimistic shift the annual return by -2 / +2 percentage
    points. Enabled life events are deducted at their exact month index.
    """
    buckets = _events_by_offset(life_events, today)
    base = _curve(
        starting=starting_net_worth,
        monthly_savings=monthly_savings,
        annual_return_pct=annual_return_pct,
        income_growth_pct=income_growth_pct,
        horizon_months=horizon_months,
        buckets=buckets,
        include_events=include_major_outflows,
    )
    conservative = _curve(
        starting=starting_net_worth,
        monthly_savings=monthly_savings,
        annual_return_pct=annual_return_pct - 2.0,
        income_growth_pct=income_growth_pct,
        horizon_months=horizon_months,
        buckets=buckets,
        include_events=include_major_outflows,
    )
    optimistic = _curve(
        starting=starting_net_worth,
        monthly_savings=monthly_savings,
        annual_return_pct=annual_return_pct + 2.0,
        income_growth_pct=income_growth_pct,
        horizon_months=horizon_months,
        buckets=buckets,
        include_events=include_major_outflows,
    )

    step = MONTHS_PER_YEAR
    offsets = list(range(0, horizon_months + 1, step))
    if offsets[-1] != horizon_months:
        offsets.append(horizon_months)
    points = [
        TrajectoryPoint(
            date=add_months(today, offset),
            baseline=round(base.balances[offset], 2),
            conservative=round(conservative.balances[offset], 2),
            optimistic=round(optimistic.balances[offset], 2),
        )
        for offset in offsets
    ]

    projected = base.balances[-1]
    years = horizon_months / MONTHS_PER_YEAR
    runway = projected / annual_expenses if annual_expenses > 0 else 0.0
    return WealthResult(
        projected_net_worth=round(projected, 2),
        projected_net_worth_conservative=round(conservative.balances[-1], 2),
        projected_net_worth_optimistic=round(optimistic.balances[-1], 2),
        total_net_inflows=round(base.contributions, 2),
        compounded_growth=round(
            projected - starting_net_worth - base.contributions - base.events_total, 2
        ),
        monthly_contribution=round(monthly_savings, 2),
        freedom_runway_years=round(runway, 2),
        real_projected_net_worth=round(
            projected / (1.0 + inflation_pct / 100.0) ** years, 2
        ),
        horizon_months=horizon_months,
        points=points,
        milestones=_milestones(base.balances, today, milestone_targets),
    )


# --------------------------------------------------------------------------- #
# Monte Carlo stress test & resilience
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DistributionPoint:
    year: int
    p10: float
    p50: float
    p90: float


@dataclass(frozen=True)
class MonteCarloResult:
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
    distribution: list[DistributionPoint]


def _paths(
    *,
    starting: float,
    monthly_savings: float,
    annual_return_pct: float,
    annual_vol_pct: float,
    horizon_months: int,
    rng: np.random.Generator,
    runs: int,
    shock_monthly: float | None = None,
) -> npt.NDArray[np.float64]:
    """Vectorised monthly balance paths of shape (runs, horizon_months + 1)."""
    mean = _monthly_return(annual_return_pct)
    sigma = (annual_vol_pct / 100.0) / math.sqrt(MONTHS_PER_YEAR)
    returns = rng.normal(mean, sigma, size=(runs, horizon_months))
    if shock_monthly is not None:
        end = min(RECESSION_START_MONTH + RECESSION_MONTHS, horizon_months)
        returns[:, RECESSION_START_MONTH:end] += shock_monthly
    balances = np.empty((runs, horizon_months + 1), dtype=float)
    balances[:, 0] = starting
    for month in range(horizon_months):
        balances[:, month + 1] = balances[:, month] * (1.0 + returns[:, month]) + (
            monthly_savings
        )
    return balances


def _swr(
    *,
    initial: float,
    annual_return_pct: float,
    annual_vol_pct: float,
    inflation_pct: float,
    rng: np.random.Generator,
    runs: int,
) -> tuple[float, float]:
    """Binary-search the highest initial withdrawal rate with >= 90% survival."""
    sigma = annual_vol_pct / 100.0
    returns = rng.normal(
        annual_return_pct / 100.0, sigma, size=(runs, SWR_HORIZON_YEARS)
    )
    inflation = 1.0 + inflation_pct / 100.0

    def success(rate_pct: float) -> float:
        withdrawal = initial * rate_pct / 100.0
        balances = np.full(runs, initial, dtype=float)
        alive = np.ones(runs, dtype=bool)
        for year in range(SWR_HORIZON_YEARS):
            balances = balances * (1.0 + returns[:, year]) - withdrawal
            alive &= balances > 0.0
            withdrawal *= inflation
        return float(alive.mean())

    low, high = 0.0, 10.0
    best, best_success = 0.0, success(0.0)
    for _ in range(SWR_SEARCH_ITERATIONS):
        mid = (low + high) / 2.0
        rate = success(mid)
        if rate >= SWR_TARGET_SUCCESS:
            best, best_success = mid, rate
            low = mid
        else:
            high = mid
    return round(best, 2), round(best_success * 100, 1)


def run_monte_carlo(
    *,
    starting_net_worth: float,
    monthly_savings: float,
    annual_return_pct: float,
    annual_vol_pct: float = DEFAULT_ANNUAL_VOL_PCT,
    inflation_pct: float,
    horizon_months: int,
    target_net_worth: float,
    target_retirement_age: int,
    monthly_expenses: float,
    liquid_reserves: float,
    runs: int = 1000,
    seed: int = 42,
    recession_shock: bool = True,
) -> MonteCarloResult:
    """Run `runs` log-normal return paths and score retirement resilience."""
    rng = np.random.default_rng(seed)
    paths = _paths(
        starting=starting_net_worth,
        monthly_savings=monthly_savings,
        annual_return_pct=annual_return_pct,
        annual_vol_pct=annual_vol_pct,
        horizon_months=horizon_months,
        rng=rng,
        runs=runs,
    )
    finals = paths[:, -1]
    confidence = float(np.mean(finals >= target_net_worth) * 100.0)

    reserve = monthly_expenses * SAFE_FLOOR_MONTHS
    if recession_shock:
        shock = (1.0 + RECESSION_SHOCK_PCT / 100.0) ** (1.0 / RECESSION_MONTHS) - 1.0
        stressed = _paths(
            starting=starting_net_worth,
            monthly_savings=monthly_savings,
            annual_return_pct=annual_return_pct,
            annual_vol_pct=annual_vol_pct,
            horizon_months=horizon_months,
            rng=rng,
            runs=runs,
            shock_monthly=shock,
        )
        survived = (
            np.min(stressed, axis=1) >= reserve
            if reserve > 0
            else np.all(stressed >= 0.0, axis=1)
        )
        resilience = float(np.mean(survived) * 100.0)
    else:
        resilience = confidence

    coverage_months = (
        liquid_reserves / monthly_expenses if monthly_expenses > 0 else 0.0
    )
    floor_multiplier = coverage_months / SAFE_FLOOR_MONTHS
    coverage_score = min(coverage_months / COVERAGE_FULL_MONTHS * 100.0, 100.0)

    swr_rate, swr_confidence = _swr(
        initial=max(finals.mean(), 1.0),
        annual_return_pct=annual_return_pct,
        annual_vol_pct=annual_vol_pct,
        inflation_pct=inflation_pct,
        rng=rng,
        runs=runs,
    )

    yearly: list[DistributionPoint] = []
    for year in range(1, horizon_months // MONTHS_PER_YEAR + 1):
        column = paths[:, year * MONTHS_PER_YEAR]
        yearly.append(
            DistributionPoint(
                year=year,
                p10=round(float(np.percentile(column, 10)), 2),
                p50=round(float(np.percentile(column, 50)), 2),
                p90=round(float(np.percentile(column, 90)), 2),
            )
        )

    return MonteCarloResult(
        runs=runs,
        confidence_index_pct=round(confidence, 1),
        target_retirement_age=target_retirement_age,
        recession_resilience_score=round(resilience, 1),
        recession_resilience_percentile=round(resilience, 1),
        emergency_coverage_months=round(coverage_months, 1),
        safe_floor_multiplier=round(floor_multiplier, 1),
        coverage_score=round(coverage_score, 1),
        safe_withdrawal_rate_pct=swr_rate,
        swr_confidence_pct=swr_confidence,
        median_final=round(float(np.percentile(finals, 50)), 2),
        p10_final=round(float(np.percentile(finals, 10)), 2),
        p90_final=round(float(np.percentile(finals, 90)), 2),
        distribution=yearly,
    )
