"""Forecast orchestration: series -> backtest -> model selection -> scenarios.

Consumes the monthly expense series only; no classification field is read.
"""

import datetime as dt

from sqlalchemy.orm import Session

from app.ml.backtesting import select_best, walk_forward
from app.ml.forecasting import (
    SES_MIN_MONTHS,
    build_daily_series,
    candidate_models,
    forecast_cone,
)
from app.ml.metrics import ErrorMetrics
from app.ml.months import month_of, next_month
from app.ml.scenarios import scenario_bounds
from app.repositories import series_repository
from app.schemas.forecast import (
    BacktestOut,
    ForecastOut,
    ForecastPointOut,
    ModelMetricsOut,
    SeriesPointOut,
    ShortTermForecastOut,
    ShortTermMetricsOut,
)
from app.services import series_service
from app.services.errors import ConflictError

MIN_MONTHS = 3
BACKTEST_MIN_TRAIN = 1  # every candidate can forecast from a single month
BACKTEST_MIN_ORIGINS = 2  # the t-approximation needs at least two residuals

SHORT_TERM_OBSERVED_DAYS = 30
SHORT_TERM_MIN_DAYS = 14


def _major(cents: float) -> float:
    return round(cents / 100, 2)


def generate_forecast(db: Session, today: dt.date) -> ForecastOut:
    """Forecast the next calendar month's total expenditure.

    History runs to the last complete month; the target is the month after
    today's month. Naive, moving-average and SES forecasts are flat, so the
    point forecast is the same for either horizon.
    """
    series = series_service.expense_series(db, today)
    n_months = len(series)
    if n_months < MIN_MONTHS:
        raise ConflictError(
            "INSUFFICIENT_DATA",
            f"Need at least {MIN_MONTHS} complete months of expense history to "
            f"forecast; found {n_months}. The current month counts once it ends.",
        )

    values = [float(v) for v in series.values]  # cents
    models = candidate_models(n_months)
    report = walk_forward(
        values,
        models,
        min_train=BACKTEST_MIN_TRAIN,
        min_origins=BACKTEST_MIN_ORIGINS,
    )
    best = select_best(report)
    baseline = max(0.0, models[best](tuple(values)))
    scenario = scenario_bounds(baseline, report.models[best].residuals)

    notes: list[str] = []
    if n_months < SES_MIN_MONTHS:
        notes.append(
            f"Only {n_months} months of history: only the naive and moving-average "
            "models were compared, so treat this as a rough guide."
        )
    if scenario.method == "t_approximation":
        notes.append(
            f"Based on only {scenario.n_residuals} backtest errors, the range uses a "
            "t-distribution approximation instead of observed error quantiles."
        )
    notes.extend(report.models[best].warnings)

    return ForecastOut(
        target_month=next_month(month_of(today)),
        selected_model=best,
        reliability=scenario.reliability,
        method=scenario.method,
        optimistic=_major(scenario.optimistic),
        baseline=_major(scenario.baseline),
        conservative=_major(scenario.conservative),
        warning=" ".join(notes) or None,
        history_start=series.months[0],
        history_months=n_months,
        backtest=BacktestOut(
            per_model={
                name: ModelMetricsOut(
                    mae=_major(m.metrics.mae),
                    rmse=_major(m.metrics.rmse),
                    mape=m.metrics.mape,
                    mape_excluded=m.metrics.mape_excluded,
                    mase=round(m.metrics.mase, 4)
                    if m.metrics.mase is not None
                    else None,
                    wape=round(m.metrics.wape, 2),
                )
                for name, m in report.models.items()
            },
            residuals_used=scenario.n_residuals,
        ),
    )


# --------------------------------------------------------------------------- #
# Short-Term Cash Flow: the 90-day ARIMA/SARIMAX cone (§4.5.1)
# --------------------------------------------------------------------------- #
def short_term(
    db: Session, *, horizon_days: int, seasonality: bool
) -> ShortTermForecastOut:
    """Daily net operating cashflow from the logging anchor to yesterday.

    Reads income and expense amounts by day only — the classifier is never
    consulted, so re-categorising a transaction cannot move the cone.
    """
    today = dt.date.today()
    anchor = series_repository.first_transaction_date(db)
    if anchor is None:
        raise ConflictError(
            "INSUFFICIENT_DATA",
            "No transactions yet, so there is no operating cashflow to model.",
        )
    end = today - dt.timedelta(days=1)  # today is still in progress
    income, expense = series_repository.income_expense_totals_by_day(db)
    net = {
        day: income.get(day, 0) - expense.get(day, 0)
        for day in set(income) | set(expense)
    }
    series = build_daily_series(net, anchor, end)
    if len(series) < SHORT_TERM_MIN_DAYS:
        raise ConflictError(
            "INSUFFICIENT_DATA",
            f"Need at least {SHORT_TERM_MIN_DAYS} days of history to model the "
            f"cashflow cone; found {len(series)}.",
        )

    cone = forecast_cone(
        list(series.values),
        horizon_days,
        seasonality=seasonality,
        dates=list(series.dates),
    )

    observed = list(zip(series.dates, series.values, strict=True))
    observed = observed[-SHORT_TERM_OBSERVED_DAYS:]
    forecast_series = [
        ForecastPointOut(
            date=(today + dt.timedelta(days=index + 1)).isoformat(),
            mean=_major(cone.mean[index]),
            ci80_low=_major(cone.ci80_low[index]),
            ci80_high=_major(cone.ci80_high[index]),
            ci95_low=_major(cone.ci95_low[index]),
            ci95_high=_major(cone.ci95_high[index]),
        )
        for index in range(horizon_days)
    ]

    days = len(series)
    mean_inflow = sum(income.values()) / days  # cents per day
    mean_outflow = sum(expense.values()) / days
    warning = None
    if cone.model_name == "ses":
        warning = (
            f"Only {days} days of history: the ARIMA cone was replaced by a flat "
            "exponential-smoothing estimate with widening bands."
        )

    return ShortTermForecastOut(
        model=cone.model_name,
        order=list(cone.order),
        seasonal_order=list(cone.seasonal_order) if cone.seasonal_order else None,
        horizon_days=horizon_days,
        seasonality=seasonality and cone.seasonal_order is not None,
        observed_series=[
            SeriesPointOut(date=day.isoformat(), value=_major(value))
            for day, value in observed
        ],
        forecast_series=forecast_series,
        projected_90d_net=_major(sum(cone.mean)),
        expected_inflow=_major(mean_inflow * horizon_days),
        expected_outflow=_major(mean_outflow * horizon_days),
        metrics=_cone_metrics_out(cone.metrics),
        aic=cone.aic,
        pvalue=cone.pvalue,
        generated_at=dt.datetime.now(),
        warning=warning,
    )


def _cone_metrics_out(
    metrics: ErrorMetrics | None,
) -> ShortTermMetricsOut | None:
    """Convert the cone's walk-forward bundle into the wire schema (major units)."""
    if metrics is None:
        return None
    return ShortTermMetricsOut(
        origins=metrics.origins,
        mase=round(metrics.mase, 4) if metrics.mase is not None else None,
        wape=round(metrics.wape, 2),
        mape=round(metrics.mape, 2) if metrics.mape is not None else None,
        mape_excluded=metrics.mape_excluded,
        changes_sign=metrics.changes_sign,
        median_abs_error=_major(metrics.abs_error_median),
        abs_error_p25=_major(metrics.abs_error_p25),
        abs_error_p75=_major(metrics.abs_error_p75),
    )
