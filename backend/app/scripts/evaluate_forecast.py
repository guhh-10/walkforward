"""Offline before/after evaluation of the cashflow forecast on seed data.

The forecasting pipeline reads income/expense amounts by date only, so this
harness rebuilds the two series the models actually consume — the monthly
expense total and the daily net operating cashflow — from a generated ledger and
reports walk-forward error metrics for a *baseline* seed (``seed_demo.py``'s
~120 days) and the *expanded* seed (``seed_cashflow.py``'s multi-year ledger).

Metrics, per the validation requirement:
  - MAE / RMSE  (absolute error, in dollars)
  - MASE / WAPE (the primary robust metrics; see app/ml/metrics.py)
  - MAPE        (percent; near-zero actuals are skipped and counted — reported
                 only where it is meaningful, i.e. never for a series that
                 changes sign such as the daily net operating cashflow)
  - bias        (mean(forecast) - mean(actual)) / mean(actual), in percent

Everything is deterministic and offline (no API server, no DB required for the
series maths; the DB is only read by the CLI entry point).

Usage (from backend/):
    python -m app.scripts.evaluate_forecast
"""

import datetime as dt
import random
import statistics
import warnings
from collections import defaultdict
from collections.abc import Sequence

import numpy as np
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.ml.backtesting import walk_forward
from app.ml.forecasting import (
    ARIMA_DAILY_ORDER,
    SEASONAL_ORDER,
    SEASONAL_PERIOD,
    DailySeries,
    build_daily_series,
    build_monthly_series,
    calendar_regressors,
    candidate_models,
)
from app.ml.metrics import mase, naive_scale, wape
from app.ml.months import last_complete_month
from app.scripts import seed_cashflow, seed_demo

# Skip near-zero daily net days in MAPE: a $0.00 net day makes the percentage
# explode. $1.00 (100 cents) is the cut-off.
DAILY_MAPE_EPS_CENTS = 100
DAILY_ORIGINS = 30  # daily walk-forward origins behind the cone metrics

# Acceptable predefined thresholds the expanded seed must clear. The monthly
# gate stays on MAPE/bias (monthly expense totals are strictly positive, so the
# percentage is well defined). The daily gate is on WAPE — the robust primary
# metric (see app/ml/metrics.py) — because the daily net series changes sign and
# near-zero days make MAPE/RMSE meaningless there.
THRESHOLDS = {
    "monthly_mape_max_pct": 12.0,
    "monthly_bias_max_abs_pct": 5.0,
    "daily_outflow_wape_max_pct": 65.0,
}

Row = tuple[dt.date, str, int]  # (date, 'income'|'expense', amount_cents)


# --------------------------------------------------------------------------- #
# Ledger builders
# --------------------------------------------------------------------------- #
def baseline_rows(today: dt.date, seed: int = seed_demo.SEED) -> list[Row]:
    """Reproduce seed_demo.py's 120-day generator as a pure (date, type, cents) list.

    Fixtures (categories, weights, merchants, amounts) are imported from
    ``seed_demo`` so the baseline matches the shipped demo seed exactly.
    """
    rng = random.Random(seed)
    start = today - dt.timedelta(days=seed_demo.HISTORY_DAYS - 1)
    weights = seed_demo._category_weights()
    categories = [category for category, _, _ in weights]
    category_weights = [weight for _, weight, _ in weights]
    rows: list[Row] = []

    for offset in range(seed_demo.HISTORY_DAYS):
        day = start + dt.timedelta(days=offset)
        for _ in range(rng.choice((1, 2, 2, 3))):
            category = rng.choices(categories, weights=category_weights, k=1)[0]
            _account_kind, options = seed_demo._expense_lookup(category)
            _description, low, high = rng.choice(options)
            rows.append((day, "expense", round(rng.uniform(low, high) * 100)))
        if day.day == 1:
            rows.append((day, "expense", 1_850_00))
        if day.day == 25:
            rows.append((day, "income", 6_800_00))
        if day.day == 12:
            rows.append((day, "income", round(rng.uniform(600, 1_800) * 100)))
        if day.day == 15:
            rows.append((day, "income", 120_00))
    return rows


def expanded_rows(
    today: dt.date, months: int = seed_cashflow.HISTORY_MONTHS
) -> list[Row]:
    """The expanded ledger as a pure (date, type, cents) list."""
    return [
        (row.date, row.type, row.amount_cents)
        for row in seed_cashflow.generate_rows(today, months)
    ]


# --------------------------------------------------------------------------- #
# Series construction (mirrors series_service / forecast_service)
# --------------------------------------------------------------------------- #
def monthly_expense_series(rows: Sequence[Row], today: dt.date):
    totals: dict[str, int] = defaultdict(int)
    for date, kind, cents in rows:
        if kind == "expense":
            totals[f"{date.year:04d}-{date.month:02d}"] += cents
    anchor = min(date for date, _, _ in rows)
    return build_monthly_series(totals, anchor, last_complete_month(today))


def daily_net_series(rows: Sequence[Row], today: dt.date):
    income: dict[dt.date, int] = defaultdict(int)
    expense: dict[dt.date, int] = defaultdict(int)
    for date, kind, cents in rows:
        (income if kind == "income" else expense)[date] += cents
    net = {day: income.get(day, 0) - expense.get(day, 0) for day in income | expense}
    anchor = min(date for date, _, _ in rows)
    return build_daily_series(net, anchor, today - dt.timedelta(days=1))


def daily_outflow_series(rows: Sequence[Row], today: dt.date):
    """Positive daily gross spending — a smooth companion to the net series."""
    expense: dict[dt.date, int] = defaultdict(int)
    for date, kind, cents in rows:
        if kind == "expense":
            expense[date] += cents
    anchor = min(date for date, _, _ in rows)
    return build_daily_series(expense, anchor, today - dt.timedelta(days=1))


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def error_metrics(
    actuals: Sequence[float], forecasts: Sequence[float], eps: float
) -> dict[str, float | int | None]:
    pairs = list(zip(actuals, forecasts, strict=True))
    mae = statistics.fmean(abs(a - f) for a, f in pairs)
    rmse = (statistics.fmean((a - f) ** 2 for a, f in pairs)) ** 0.5
    pct = [abs(a - f) / abs(a) for a, f in pairs if abs(a) > eps]
    mean_actual = statistics.fmean(a for a, _ in pairs)
    bias = (
        (statistics.fmean(f for _, f in pairs) - mean_actual) / mean_actual * 100
        if mean_actual
        else 0.0
    )
    return {
        "mae": mae,
        "rmse": rmse,
        "mape": statistics.fmean(pct) * 100 if pct else None,
        "mape_excluded": len(pairs) - len(pct),
        "wape": wape(actuals, forecasts),
        "mase": mase(actuals, forecasts, scale=naive_scale(list(actuals))),
        "bias_pct": bias,
        "n": len(pairs),
    }


def evaluate_monthly(rows: Sequence[Row], today: dt.date) -> dict:
    series = monthly_expense_series(rows, today)
    values = [float(v) for v in series.values]
    models = candidate_models(len(series))
    report = walk_forward(values, models, min_train=1, min_origins=2)
    per_model = {
        name: error_metrics(backtest.actuals, backtest.forecasts, eps=1.0)
        for name, backtest in report.models.items()
    }
    best = min(
        per_model,
        key=lambda name: float(per_model[name]["mae"] or float("inf")),
    )
    return {
        "months": len(series),
        "models_available": list(models),
        "selected": best,
        "selected_metrics": per_model[best],
        "per_model": per_model,
    }


def _daily_walk_forward(
    series: DailySeries, origins: int, eps: float
) -> dict[str, float | int | None]:
    """The cone spec (ARIMA + weekly seasonality + calendar exog), refit at each
    of the last `origins` days.

    Mirrors ``app.ml.forecasting``'s daily cone: the day-of-month exogenous
    regressors (spec B/D) are attached to both the training window and the
    one-step-ahead forecast, so this harness scores the *improved* model.
    """
    y = np.asarray(series.values, dtype=float)
    regressors = calendar_regressors(series.dates)
    actuals: list[float] = []
    forecasts: list[float] = []
    for step in range(origins, 0, -1):
        cut = len(y) - step
        train = y[:cut]
        actual = float(y[cut])
        seasonal = SEASONAL_ORDER if len(train) >= 2 * SEASONAL_PERIOD else (0, 0, 0, 0)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = SARIMAX(
                    train,
                    exog=regressors[:cut],
                    order=ARIMA_DAILY_ORDER,
                    seasonal_order=seasonal,
                    trend="n",
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                forecast = model.fit(disp=False).get_forecast(
                    steps=1, exog=regressors[cut : cut + 1]
                )
                predicted = float(forecast.predicted_mean[0])
        except (ValueError, np.linalg.LinAlgError):
            continue
        actuals.append(actual)
        forecasts.append(predicted)
    if not actuals:
        return {
            "mae": None,
            "rmse": None,
            "mape": None,
            "mape_excluded": 0,
            "wape": None,
            "mase": None,
            "bias_pct": None,
            "n": 0,
        }
    return error_metrics(actuals, forecasts, eps=eps)


def evaluate_daily(
    rows: Sequence[Row], today: dt.date, origins: int = DAILY_ORIGINS
) -> dict:
    net = daily_net_series(rows, today)
    outflow = daily_outflow_series(rows, today)
    return {
        "days": len(net),
        "origins": origins,
        "net": _daily_walk_forward(net, origins, DAILY_MAPE_EPS_CENTS),
        "outflow": _daily_walk_forward(outflow, origins, eps=1.0),
    }


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def _num(value: float | int | None, unit: str = "") -> str:
    if value is None:
        return "n/a"
    return f"{value:,.2f}{unit}"


def _usd(cents: float | int | None) -> str:
    if cents is None:
        return "n/a"
    return f"${cents / 100:,.2f}"


def evaluate_all(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    baseline = baseline_rows(today)
    expanded = expanded_rows(today)
    return {
        "baseline": {
            "monthly": evaluate_monthly(baseline, today),
            "daily": evaluate_daily(baseline, today),
        },
        "expanded": {
            "monthly": evaluate_monthly(expanded, today),
            "daily": evaluate_daily(expanded, today),
        },
    }


def _print_block(label: str, monthly: dict, daily: dict) -> None:
    sel = monthly["selected_metrics"]
    print(f"\n[{label}]")
    print(
        f"  monthly: {monthly['months']} months, models {monthly['models_available']}, "
        f"selected '{monthly['selected']}'"
    )
    print(
        f"    MAE {_usd(sel['mae'])}  RMSE {_usd(sel['rmse'])}  "
        f"MAPE {_num(sel['mape'], '%')}  bias {_num(sel['bias_pct'], '%')}"
    )
    print(f"  daily  : {daily['days']} days, {daily['origins']}-origin backtest")
    for series in ("net", "outflow"):
        m = daily[series]
        print(
            f"    {series:>7} MAE {_usd(m['mae'])}  RMSE {_usd(m['rmse'])}  "
            f"MASE {_num(m['mase'])}  WAPE {_num(m['wape'], '%')}  "
            f"bias {_num(m['bias_pct'], '%')}"
        )


def main() -> int:
    today = dt.date.today()
    results = evaluate_all(today)
    print("=" * 72)
    print("Short-term cashflow forecast: baseline vs expanded seed")
    print("=" * 72)
    _print_block("BASELINE (seed_demo, ~120 days)", **results["baseline"])
    _print_block("EXPANDED (seed_cashflow, multi-year)", **results["expanded"])

    base, exp = results["baseline"], results["expanded"]
    b, e = base["monthly"]["selected_metrics"], exp["monthly"]["selected_metrics"]
    print("\nImprovement (monthly selected model):")
    print(f"  MAPE {_num(b['mape'], '%')} -> {_num(e['mape'], '%')}")
    print(f"  RMSE {_usd(b['rmse'])} -> {_usd(e['rmse'])}")
    print(
        f"  |bias| {_num(abs(b['bias_pct']), '%')} -> {_num(abs(e['bias_pct']), '%')}"
    )
    for series in ("net", "outflow"):
        db = base["daily"][series]
        de = exp["daily"][series]
        print(f"Change (daily {series} cone backtest, robust metrics):")
        print(f"  MASE {_num(db['mase'])} -> {_num(de['mase'])}")
        print(f"  WAPE {_num(db['wape'], '%')} -> {_num(de['wape'], '%')}")
        print(f"  RMSE {_usd(db['rmse'])} -> {_usd(de['rmse'])}")

    monthly_ok = (
        e["mape"] is not None
        and e["mape"] <= THRESHOLDS["monthly_mape_max_pct"]
        and abs(e["bias_pct"]) <= THRESHOLDS["monthly_bias_max_abs_pct"]
    )
    outflow_wape = exp["daily"]["outflow"]["wape"]
    daily_ok = (
        outflow_wape is not None
        and outflow_wape <= THRESHOLDS["daily_outflow_wape_max_pct"]
    )
    print("\nThresholds:")
    print(
        f"  monthly MAPE <= {THRESHOLDS['monthly_mape_max_pct']}%  "
        f"|bias| <= {THRESHOLDS['monthly_bias_max_abs_pct']}%  -> "
        f"{'PASS' if monthly_ok else 'FAIL'}"
    )
    print(
        f"  daily outflow WAPE <= {THRESHOLDS['daily_outflow_wape_max_pct']}%"
        f"  -> {'PASS' if daily_ok else 'FAIL'}"
    )
    return 0 if (monthly_ok and daily_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
