"""Incremental A-E comparison for the short-term cashflow cone.

Rebuilds the daily net / gross-inflow / gross-outflow series from the expanded
seed ledger and re-runs the walk-forward cone backtest under each successive
configuration from the improvement spec, so every change can be attributed to a
concrete delta in the *same* metrics:

  baseline  the as-shipped cone (ARIMA(2,1,1) x (0,0,1,7), no exog, 5 origins,
            headline = mean MAPE over the 5 points)
  A  robust metrics framework: MASE / WAPE, median + IQR, MAPE withheld on the
     sign-changing net series
  B  day-of-month calendar regressors: a monthly Fourier basis as exog
  C  backtest configuration: CONE_BACKTEST_ORIGINS 5 -> 30, median statistic
  D  recurring-spike components: rent (1st) / payroll (25th) anchor dummies
  E  tuned orders: MASE objective, D=1 excluded -> (2,1,1) x (1,0,0,7)

Everything is deterministic and offline (no API server, no DB required).

Usage (from backend/):
    python -m app.scripts.compare_improvements
"""

import datetime as dt
import math
import statistics
import warnings
from collections import defaultdict
from collections.abc import Sequence

import numpy as np
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.ml.forecasting import (
    ANCHOR_DAYS,
    MONTH_CYCLE_DAYS,
    MONTH_HARMONICS,
    SEASONAL_PERIOD,
    build_daily_series,
)
from app.ml.metrics import ErrorMetrics, compute_error_metrics
from app.scripts.evaluate_forecast import expanded_rows

MIN_TRAIN = 21  # shortest training window in the cone backtest
NET_MAPE_EPS = 100  # skip near-zero net days in the (legacy) mean-MAPE column

Row = tuple[dt.date, str, int]  # (date, 'income'|'expense', amount_cents)


# --------------------------------------------------------------------------- #
# Series construction (mirrors forecast_service's daily mounts)
# --------------------------------------------------------------------------- #
def _daily(rows: Sequence[Row], today: dt.date, kinds: set[str], sign: int):
    totals: dict[dt.date, int] = defaultdict(int)
    for date, kind, cents in rows:
        if kind in kinds:
            totals[date] += cents
    net = {day: sign * cents for day, cents in totals.items()}
    anchor = min(date for date, _, _ in rows)
    return build_daily_series(net, anchor, today - dt.timedelta(days=1))


def daily_net_series(rows: Sequence[Row], today: dt.date):
    """Signed daily net operating cashflow: income - expense."""
    income = _daily(rows, today, {"income"}, +1)
    expense = _daily(rows, today, {"expense"}, -1)
    merged = {
        day: income.values[i] + expense.values[i] for i, day in enumerate(income.dates)
    }
    anchor = min(date for date, _, _ in rows)
    return build_daily_series(merged, anchor, today - dt.timedelta(days=1))


def daily_gross_series(rows: Sequence[Row], today: dt.date, kind: str):
    """Positive daily gross flow for one side of the ledger."""
    return _daily(rows, today, {kind}, +1)


# --------------------------------------------------------------------------- #
# Parametrised cone backtest
# --------------------------------------------------------------------------- #
def _regressors(
    dates: Sequence[dt.date], *, fourier: bool, anchors: bool
) -> np.ndarray | None:
    """Day-of-month exog, toggleable to isolate B (Fourier) from D (anchors)."""
    day = np.asarray([d.day for d in dates], dtype=float)
    columns: list[np.ndarray] = []
    if fourier:
        for harmonic in range(1, MONTH_HARMONICS + 1):
            angle = 2.0 * math.pi * harmonic * day / MONTH_CYCLE_DAYS
            columns.append(np.sin(angle))
            columns.append(np.cos(angle))
    if anchors:
        for anchor in ANCHOR_DAYS:
            columns.append((day == anchor).astype(float))
    if not columns:
        return None
    return np.column_stack(columns)


def walk_forward(
    values: Sequence[float],
    dates: Sequence[dt.date],
    *,
    orders: tuple[int, int, int],
    seasonal_pq: tuple[int, int],
    fourier: bool,
    anchors: bool,
    origins: int,
) -> tuple[ErrorMetrics | None, list[float], list[float], list[dt.date]]:
    """Refit the cone spec at the last `origins` days; return metrics + pairs."""
    y = np.asarray(values, dtype=float)
    n = len(y)
    if n < origins + MIN_TRAIN:
        return None, [], [], []
    reg = _regressors(dates, fourier=fourier, anchors=anchors)
    seasonal_full = (seasonal_pq[0], 0, seasonal_pq[1], SEASONAL_PERIOD)
    actuals: list[float] = []
    forecasts: list[float] = []
    scored_dates: list[dt.date] = []
    for step in range(origins, 0, -1):
        cut = n - step
        train = y[:cut]
        actual = float(y[cut])
        train_exog = reg[:cut] if reg is not None else None
        future_exog = reg[cut : cut + 1] if reg is not None else None
        seasonal = seasonal_full if len(train) >= 2 * SEASONAL_PERIOD else (0, 0, 0, 0)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = SARIMAX(
                    train,
                    exog=train_exog,
                    order=orders,
                    seasonal_order=seasonal,
                    trend="n",
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                fitted = model.fit(disp=False)
                forecast = (
                    fitted.get_forecast(steps=1, exog=future_exog)
                    if future_exog is not None
                    else fitted.get_forecast(steps=1)
                )
                predicted = float(forecast.predicted_mean[0])
        except (ValueError, np.linalg.LinAlgError):
            continue
        if not math.isfinite(predicted):
            continue
        actuals.append(actual)
        forecasts.append(predicted)
        scored_dates.append(dates[cut])
    if not actuals:
        return None, [], [], []
    return (
        compute_error_metrics(actuals, forecasts, origins=len(actuals)),
        actuals,
        forecasts,
        scored_dates,
    )


def mean_mape(
    actuals: Sequence[float], forecasts: Sequence[float], eps: float
) -> float | None:
    """The legacy headline: the plain mean of per-point APE (near-zero skipped)."""
    pct = [
        abs(a - f) / abs(a)
        for a, f in zip(actuals, forecasts, strict=True)
        if abs(a) > eps
    ]
    return statistics.fmean(pct) * 100 if pct else None


# --------------------------------------------------------------------------- #
# The incremental configuration ladder
# --------------------------------------------------------------------------- #
class Stage:
    def __init__(
        self,
        name: str,
        *,
        orders: tuple[int, int, int],
        seasonal_pq: tuple[int, int],
        fourier: bool,
        anchors: bool,
        origins: int,
    ) -> None:
        self.name = name
        self.orders = orders
        self.seasonal_pq = seasonal_pq
        self.fourier = fourier
        self.anchors = anchors
        self.origins = origins


BASE = (2, 1, 1)
BASE_SEASONAL = (0, 1)  # (P, Q) of the shipped (0,0,1,7)
TUNED_SEASONAL = (1, 0)  # (P, Q) of the tuned (1,0,0,7)

STAGES: list[Stage] = [
    Stage(
        "baseline",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=False,
        anchors=False,
        origins=5,
    ),
    Stage(
        "A metrics",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=False,
        anchors=False,
        origins=5,
    ),
    Stage(
        "B calendar",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=True,
        anchors=False,
        origins=5,
    ),
    Stage(
        "C origins",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=True,
        anchors=False,
        origins=30,
    ),
    Stage(
        "D anchors",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=True,
        anchors=True,
        origins=30,
    ),
    Stage(
        "E orders",
        orders=BASE,
        seasonal_pq=TUNED_SEASONAL,
        fourier=True,
        anchors=True,
        origins=30,
    ),
]

SERIES = ("net", "inflow", "outflow")

# Controlled cabinet: origins pinned at 30 so the model-spec changes
# (B day-of-month exog, D rent/payroll anchors, E tuned orders) are isolated
# from the backtest-window change (C).
CONTROLLED: list[Stage] = [
    Stage(
        "original",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=False,
        anchors=False,
        origins=30,
    ),
    Stage(
        "B+D exog",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=True,
        anchors=True,
        origins=30,
    ),
    Stage(
        "E tuned",
        orders=BASE,
        seasonal_pq=TUNED_SEASONAL,
        fourier=True,
        anchors=True,
        origins=30,
    ),
]


def _series(rows: Sequence[Row], today: dt.date) -> dict[str, tuple[list, list]]:
    net = daily_net_series(rows, today)
    inflow = daily_gross_series(rows, today, "income")
    outflow = daily_gross_series(rows, today, "expense")
    return {
        "net": (list(net.values), list(net.dates)),
        "inflow": (list(inflow.values), list(inflow.dates)),
        "outflow": (list(outflow.values), list(outflow.dates)),
    }


def _run(stages: Sequence[Stage], data: dict) -> dict[str, dict[str, dict]]:
    out: dict[str, dict[str, dict]] = {series: {} for series in SERIES}
    for stage in stages:
        for series in SERIES:
            values, dates = data[series]
            metrics, actuals, forecasts, _scored = walk_forward(
                values,
                dates,
                orders=stage.orders,
                seasonal_pq=stage.seasonal_pq,
                fourier=stage.fourier,
                anchors=stage.anchors,
                origins=stage.origins,
            )
            out[series][stage.name] = {
                "metrics": metrics,
                "mean_mape": mean_mape(actuals, forecasts, NET_MAPE_EPS),
            }
    return out


def evaluate(today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    data = _series(expanded_rows(today), today)
    return {
        "days": len(data["net"][0]),
        "ladder": _run(STAGES, data),
        "controlled": _run(CONTROLLED, data),
    }


SPIKE_ORIGINS = 90  # ~3 months, so a handful of rent/payroll events land in-window
SPIKE_CONFIGS = {
    "original": Stage(
        "original",
        orders=BASE,
        seasonal_pq=BASE_SEASONAL,
        fourier=False,
        anchors=False,
        origins=SPIKE_ORIGINS,
    ),
    "modified": Stage(
        "modified",
        orders=BASE,
        seasonal_pq=TUNED_SEASONAL,
        fourier=True,
        anchors=True,
        origins=SPIKE_ORIGINS,
    ),
}


def spike_breakdown(
    today: dt.date | None = None,
) -> dict[str, dict[str, tuple[int, float]]]:
    """Median |error| split by rent/payroll anchor days vs every other day (spec D).

    Isolates the spike contribution: if the anchor dummies work, the error on the
    1st/25th should collapse while the non-anchor error stays flat or improves
    (i.e. the spikes are captured without distorting the rest of the series).
    """
    today = today or dt.date.today()
    values, dates = _series(expanded_rows(today), today)["net"]
    out: dict[str, dict[str, tuple[int, float]]] = {}
    for label, stage in SPIKE_CONFIGS.items():
        _m, actuals, forecasts, scored = walk_forward(
            values,
            dates,
            orders=stage.orders,
            seasonal_pq=stage.seasonal_pq,
            fourier=stage.fourier,
            anchors=stage.anchors,
            origins=stage.origins,
        )
        buckets: dict[str, list[float]] = {"anchor": [], "other": []}
        for day, actual, forecast in zip(scored, actuals, forecasts, strict=True):
            key = "anchor" if day.day in ANCHOR_DAYS else "other"
            buckets[key].append(abs(actual - forecast) / 100)
        out[label] = {
            key: (len(vals), statistics.median(vals) if vals else math.nan)
            for key, vals in buckets.items()
        }
    return out


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #
def _f(value: float | None, unit: str = "", digits: int = 2) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.{digits}f}{unit}"


def _print_series(title: str, rows: dict[str, dict]) -> None:
    print(f"\n=== {title} ===")
    header = (
        f"{'stage':<11} {'n':>3} {'MASE':>7} {'WAPE%':>8} "
        f"{'med|c|':>10} {'p25':>9} {'p75':>9} {'meanMAPE%':>10} {'MAPE%':>8}"
    )
    print(header)
    print("-" * len(header))
    for stage_name, payload in rows.items():
        m: ErrorMetrics | None = payload["metrics"]
        if m is None:
            print(f"{stage_name:<11} {'--':>3}  (not enough history)")
            continue
        mase = _f(m.mase, "", 3)
        wape = _f(m.wape, "", 2)
        med = _f(m.abs_error_median / 100, "", 0)
        p25 = _f(m.abs_error_p25 / 100, "", 0)
        p75 = _f(m.abs_error_p75 / 100, "", 0)
        mm = _f(payload["mean_mape"], "", 1)
        mape = _f(m.mape, "", 1) if m.mape is not None else "withheld"
        print(
            f"{stage_name:<11} {m.n:>3} {mase:>7} {wape:>8} "
            f"{med:>10} {p25:>9} {p75:>9} {mm:>10} {mape:>8}"
        )


def main() -> int:
    today = dt.date.today()
    results = evaluate(today)
    days = results["days"]

    print("=" * 96)
    print("Short-term cone: incremental A-E improvement comparison (expanded seed)")
    print(f"ledger days: {days}   origins: 5 -> 30   weekly period s={SEASONAL_PERIOD}")
    print("=" * 96)

    print("\n--- INCREMENTAL LADDER (baseline -> A -> B -> C -> D -> E) ---")
    for series in SERIES:
        _print_series(f"daily {series} :: walk-forward cone", results["ladder"][series])

    print("\n--- CONTROLLED CABINET (origins pinned at 30) ---")
    for series in SERIES:
        _print_series(
            f"daily {series} :: model spec isolated", results["controlled"][series]
        )

    print(f"\n--- SPIKE ISOLATION (spec D) :: net series, {SPIKE_ORIGINS} origins ---")
    spikes = spike_breakdown(today)
    header = (
        f"{'stage':<11} {'anchor n':>9} {'anchor med':>11} "
        f"{'other n':>9} {'other med':>10}"
    )
    print(header)
    print("-" * len(header))
    for label, buckets in spikes.items():
        an, am = buckets["anchor"]
        on, om = buckets["other"]
        print(f"{label:<11} {an:>9} {am:>11,.0f} {on:>9} {om:>10,.0f}")
    print(
        "  (median |error| in dollars; 'anchor' = the 1st and 25th, i.e. rent+payroll)"
    )

    print("\nNotes:")
    print("  * MASE < 1 beats a lag-1 random walk; the daily net series changes")
    print("    sign, so its MAPE column is intentionally withheld (spec A).")
    print("  * median |c| is the robust central statistic replacing the 5-point")
    print("    mean; p25/p75 are its IQR (spec C).")
    print("  * 5-origin stats are computed on only the last 5 ledger days, so a")
    print("    run of zero-flow days can make MASE/WAPE degenerate (see inflow).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
