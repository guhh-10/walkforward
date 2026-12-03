"""Grid-search the daily cone's ``(p,d,q)(P,D,Q,s)`` orders against MASE.

Spec E: the optimisation objective is **MASE** (mean absolute scaled error) and
the candidate space excludes every configuration with seasonal differencing
(``D == 1``). The search runs a horizon-1 walk-forward backtest over the
expanded seed ledger, so the selected orders are reproducible and independent of
whatever is in the live database.

Each candidate is scored exactly like production: the same day-of-month
exogenous regressors (spec B) and the same expanding-window harness. The winner
is the lowest median MASE across the search origins, with WAPE shown for
context.

Usage (from backend/):
    python -m app.scripts.tune_cone
"""

import datetime as dt
import warnings

import numpy as np
import numpy.typing as npt
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.ml.forecasting import calendar_regressors
from app.ml.metrics import compute_error_metrics
from app.scripts.evaluate_forecast import daily_net_series, expanded_rows

SEASONAL_PERIOD = 7
ORIGINS = 30  # search backtest length; matches CONE_BACKTEST_ORIGINS
MIN_TRAIN = 21

# (p, d, q) with d pinned at 1 (the net series is a random walk in level).
PQR_CANDIDATES = [
    (0, 1, 0),
    (1, 1, 0),
    (0, 1, 1),
    (1, 1, 1),
    (2, 1, 1),
    (1, 1, 2),
    (2, 1, 2),
]
# (P, Q); D is pinned at 0 because seasonal differencing is excluded by spec E.
SEASONAL_PQ_CANDIDATES = [(0, 0), (1, 0), (0, 1)]


def _walk_forward(
    values: npt.NDArray[np.float64],
    regressors: npt.NDArray[np.float64],
    order: tuple[int, int, int],
    seasonal_order: tuple[int, int, int, int],
) -> tuple[list[float], list[float]]:
    """Horizon-1 expanding-window backtest of one candidate over the last origins."""
    actuals: list[float] = []
    forecasts: list[float] = []
    for step in range(ORIGINS, 0, -1):
        cut = len(values) - step
        train = values[:cut]
        actual = float(values[cut])
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = SARIMAX(
                    train,
                    exog=regressors[:cut],
                    order=order,
                    seasonal_order=seasonal_order,
                    trend="n",
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = model.fit(disp=False)
                forecast = fitted.get_forecast(steps=1, exog=regressors[cut : cut + 1])
                predicted = float(forecast.predicted_mean[0])
        except (ValueError, np.linalg.LinAlgError):
            continue
        if not np.isfinite(predicted):
            continue
        actuals.append(actual)
        forecasts.append(predicted)
    return actuals, forecasts


def search(today: dt.date | None = None) -> list[dict]:
    """Score every candidate; return the rows sorted by MASE (best first)."""
    today = today or dt.date.today()
    series = daily_net_series(expanded_rows(today), today)
    values = np.asarray(series.values, dtype=float)
    regressors = calendar_regressors(series.dates)

    rows: list[dict] = []
    for pqr in PQR_CANDIDATES:
        for seasonal_pq in SEASONAL_PQ_CANDIDATES:
            seasonal_order = (*seasonal_pq, 0, SEASONAL_PERIOD)
            actuals, forecasts = _walk_forward(values, regressors, pqr, seasonal_order)
            if not actuals:
                continue
            metrics = compute_error_metrics(actuals, forecasts)
            rows.append(
                {
                    "order": pqr,
                    "seasonal_order": seasonal_order,
                    "mase": metrics.mase,
                    "wape": metrics.wape,
                    "median_abs_cents": metrics.abs_error_median,
                    "origins": metrics.origins,
                }
            )
    rows.sort(key=lambda row: (row["mase"] is None, row["mase"] or 0.0))
    return rows


def main() -> int:
    rows = search()
    if not rows:
        print("No candidate could be fitted on the seed ledger.")
        return 1
    print("=" * 84)
    print("Daily cone hyperparameter search — objective MASE (D=1 excluded)")
    print("=" * 84)
    print(
        f"{'order':>12}  {'seasonal':>12}  {'MASE':>7}  {'WAPE%':>8}  "
        f"{'median|c|':>10}  {'origins':>7}"
    )
    for row in rows:
        mase = f"{row['mase']:.4f}" if row["mase"] is not None else "n/a"
        print(
            f"{row['order']!s:>12}  {row['seasonal_order']!s:>12}  "
            f"{mase:>7}  {row['wape']:>8.2f}  {row['median_abs_cents']:>10.0f}  "
            f"{row['origins']:>7}"
        )
    best = rows[0]
    print("-" * 84)
    print(
        f"Selected: ARIMA{best['order']} x {best['seasonal_order']}  "
        f"MASE {best['mase']:.4f}  WAPE {best['wape']:.2f}%"
    )
    print(
        "Bake these into app/ml/forecasting.py: ARIMA_DAILY_ORDER and SEASONAL_ORDER."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
