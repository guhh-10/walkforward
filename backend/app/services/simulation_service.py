"""Wealth projection and Monte Carlo orchestration for Forecasting v2 (§4.5.2-3).

Defaults are derived from the workspace's own data — portfolio value from the
Investments domain and average monthly spend from the transaction history — so
the endpoints stay stateless while still reflecting the live book.
"""

import datetime as dt

from sqlalchemy.orm import Session

from app.ml.simulation import LifeEventSpec, run_monte_carlo, simulate_wealth
from app.repositories import investment_repository
from app.schemas.forecast import (
    DistributionPointOut,
    MilestoneCrossingOut,
    MonteCarloIn,
    MonteCarloOut,
    TrajectoryPointOut,
    WealthSimulateIn,
    WealthSimulationOut,
)
from app.services import series_service

# Horizon pills map onto a fixed month count; Retirement assumes a 30-year run.
HORIZON_MONTHS: dict[str, int] = {
    "1Y": 12,
    "3Y": 36,
    "5Y": 60,
    "10Y": 120,
    "Retirement": 360,
}
SWR_YEARS = 35
DEFAULT_TARGET_MULTIPLE = 25.0  # the 4% rule: 25x annual spend


def _portfolio_value(db: Session) -> float:
    total = sum(
        holding.shares * holding.current_price_cents
        for holding in investment_repository.list_holdings(db)
        if not holding.is_watchlist
    )
    return round(total / 100, 2)


def _liquid_reserves(db: Session) -> float:
    total = sum(
        holding.shares * holding.current_price_cents
        for holding in investment_repository.list_holdings(db)
        if not holding.is_watchlist and holding.asset_class == "cash"
    )
    return round(total / 100, 2)


def _avg_monthly_expense(db: Session, today: dt.date) -> float:
    series = series_service.expense_series(db, today)
    if not series.values:
        return 0.0
    return round(sum(series.values) / len(series.values) / 100, 2)


def simulate(db: Session, data: WealthSimulateIn) -> WealthSimulationOut:
    """Baseline / Conservative / Optimistic monthly trajectories (§4.5.2)."""
    today = dt.date.today()
    starting = (
        data.starting_net_worth
        if data.starting_net_worth is not None
        else _portfolio_value(db)
    )
    annual_expenses = (
        data.annual_expenses
        if data.annual_expenses is not None
        else _avg_monthly_expense(db, today) * 12
    )
    events = [
        LifeEventSpec(
            name=event.name,
            icon=event.icon,
            amount=event.amount,
            event_date=event.event_date,
            is_enabled=event.is_enabled,
        )
        for event in data.life_events
    ]
    result = simulate_wealth(
        starting_net_worth=starting,
        monthly_savings=data.monthly_savings,
        annual_return_pct=data.annual_return_pct,
        inflation_pct=data.inflation_pct,
        income_growth_pct=data.income_growth_pct,
        horizon_months=HORIZON_MONTHS[data.horizon],
        include_major_outflows=data.include_major_outflows,
        life_events=events,
        milestone_targets=list(data.milestone_targets),
        annual_expenses=annual_expenses,
        today=today,
    )
    return WealthSimulationOut(
        projected_net_worth=result.projected_net_worth,
        projected_net_worth_conservative=result.projected_net_worth_conservative,
        projected_net_worth_optimistic=result.projected_net_worth_optimistic,
        total_net_inflows=result.total_net_inflows,
        compounded_growth=result.compounded_growth,
        monthly_contribution=result.monthly_contribution,
        freedom_runway_years=result.freedom_runway_years,
        real_projected_net_worth=result.real_projected_net_worth,
        horizon_months=result.horizon_months,
        points=[
            TrajectoryPointOut(
                date=point.date.isoformat(),
                label=f"{point.date.year}-{point.date.month:02d}",
                baseline=point.baseline,
                conservative=point.conservative,
                optimistic=point.optimistic,
            )
            for point in result.points
        ],
        milestones=[
            MilestoneCrossingOut(
                name=item.name, date=item.date.isoformat(), amount=item.amount
            )
            for item in result.milestones
        ],
    )


def monte_carlo(db: Session, data: MonteCarloIn) -> MonteCarloOut:
    """1,000-path stress test with the SWR binary search (§4.5.3)."""
    today = dt.date.today()
    starting = (
        data.starting_net_worth
        if data.starting_net_worth is not None
        else _portfolio_value(db)
    )
    monthly_expenses = (
        data.monthly_expenses
        if data.monthly_expenses is not None
        else _avg_monthly_expense(db, today)
    )
    liquid = (
        data.liquid_reserves
        if data.liquid_reserves is not None
        else _liquid_reserves(db)
    )
    years = max(data.target_retirement_age - data.current_age, 1)
    if data.target_net_worth is not None:
        target = data.target_net_worth
    elif monthly_expenses > 0:
        target = monthly_expenses * 12 * DEFAULT_TARGET_MULTIPLE
    else:
        target = max(starting, 1.0)
    result = run_monte_carlo(
        starting_net_worth=starting,
        monthly_savings=data.monthly_savings,
        annual_return_pct=data.annual_return_pct,
        annual_vol_pct=data.annual_vol_pct,
        inflation_pct=data.inflation_pct,
        horizon_months=years * 12,
        target_net_worth=target,
        target_retirement_age=data.target_retirement_age,
        monthly_expenses=monthly_expenses,
        liquid_reserves=liquid,
        runs=data.runs,
        seed=data.seed,
        recession_shock=data.recession_shock,
    )
    return MonteCarloOut(
        runs=result.runs,
        confidence_index_pct=result.confidence_index_pct,
        target_retirement_age=result.target_retirement_age,
        recession_resilience_score=result.recession_resilience_score,
        recession_resilience_percentile=result.recession_resilience_percentile,
        emergency_coverage_months=result.emergency_coverage_months,
        safe_floor_multiplier=result.safe_floor_multiplier,
        coverage_score=result.coverage_score,
        safe_withdrawal_rate_pct=result.safe_withdrawal_rate_pct,
        swr_confidence_pct=result.swr_confidence_pct,
        median_final=result.median_final,
        p10_final=result.p10_final,
        p90_final=result.p90_final,
        distribution=[
            DistributionPointOut(
                year=point.year, p10=point.p10, p50=point.p50, p90=point.p90
            )
            for point in result.distribution
        ],
    )
