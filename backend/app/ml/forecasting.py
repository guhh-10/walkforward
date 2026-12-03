"""Monthly series construction and the simplest candidate forecasters.

Everything here consumes transaction amounts and dates only. No classification
field is read at any point, so classifier errors cannot reach the forecast.
"""

import datetime as dt
import math
import statistics
import warnings
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

import numpy as np
import numpy.typing as npt
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import SimpleExpSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

from app.ml.metrics import ErrorMetrics, compute_error_metrics
from app.ml.months import month_of, month_range

# A forecaster maps the history observed so far to a one-step-ahead forecast.
# It must be stateless: the backtest harness calls it once per origin.
Forecaster = Callable[[Sequence[float]], float]

SES_MIN_MONTHS = 6
ARIMA_MIN_MONTHS = 12  # the candidate joins once the series is this long
ARIMA_MIN_TRAIN = 8  # shorter backtest histories fall back to SES
ARIMA_ORDER = (1, 1, 1)


@dataclass(frozen=True)
class MonthlySeries:
    """Total monthly expenditure in integer cents, one value per consecutive month."""

    months: tuple[str, ...]  # 'YYYY-MM', oldest first, no gaps
    values: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.months) != len(self.values):
            raise ValueError("months and values must have the same length")

    def __len__(self) -> int:
        return len(self.values)

    @property
    def anchor_month(self) -> str | None:
        """First month of the series (the logging anchor), or None when empty."""
        return self.months[0] if self.months else None


def build_monthly_series(
    totals: Mapping[str, int], anchor: dt.date, end_month: str
) -> MonthlySeries:
    """Complete the month grid from the logging anchor to `end_month` (inclusive).

    - Months with no logged expenses inside the grid become real zeros.
    - Months before the anchor's month are excluded, not zero-filled.
    - Totals outside the grid (before the anchor, after `end_month`) are ignored.
    - An anchor after `end_month` yields an empty series.
    """
    months = month_range(month_of(anchor), end_month)
    return MonthlySeries(
        months=tuple(months),
        values=tuple(totals.get(month, 0) for month in months),
    )


# ---------- candidate forecasters ----------
def naive(history: Sequence[float]) -> float:
    """Next month equals the last observed month."""
    if not history:
        raise ValueError("naive forecast needs at least one observation")
    return float(history[-1])


def moving_average(k: int) -> Forecaster:
    """Mean of the last k months (of all of them while fewer than k exist)."""
    if k < 1:
        raise ValueError("k must be at least 1")

    def forecast(history: Sequence[float]) -> float:
        if not history:
            raise ValueError("moving average needs at least one observation")
        return statistics.fmean(history[-k:])

    return forecast


def simple_exp_smoothing(history: Sequence[float]) -> float:
    """Simple exponential smoothing fitted with statsmodels.

    statsmodels estimates the smoothing constant and the initial level by
    minimising the in-sample one-step SSE; the returned value is the
    one-step-ahead forecast. On a series with fewer than two observations there
    is nothing to fit, so the single observation is returned as-is.
    """
    if not history:
        raise ValueError("exponential smoothing needs at least one observation")
    if len(history) < 2:
        return float(history[0])
    with warnings.catch_warnings():
        # A perfect in-sample fit (an all-zero or constant history, which
        # zero-filled months produce) makes statsmodels' AIC/BIC divide by zero.
        # Only the forecast is used here, so that warning carries no signal. The
        # guard spans both calls because forecast() re-fits internally.
        warnings.simplefilter("ignore", RuntimeWarning)
        # statsmodels ships no type information, so everything it returns is
        # Unknown to the type checker; the single step forecast below is a float
        # array.
        model: Any = SimpleExpSmoothing(
            np.asarray(history, dtype=float), initialization_method="estimated"
        )
        forecast = cast(npt.NDArray[np.float64], model.fit(optimized=True).forecast(1))
    return float(forecast[0])


# ---------- the fixed core candidate set ----------
def candidate_models(n_months: int) -> dict[str, Forecaster]:
    """Naive and MA3 always; SES from 6 months; ARIMA from 12."""
    models: dict[str, Forecaster] = {"naive": naive, "ma3": moving_average(3)}
    if n_months >= SES_MIN_MONTHS:
        models["ses"] = simple_exp_smoothing
    if n_months >= ARIMA_MIN_MONTHS:
        models["arima"] = arima
    return models


def _arima_fallback(history: Sequence[float]) -> float:
    # The warning text is constant, so walk_forward de-duplicates it into one note.
    warnings.warn(
        "ARIMA could not be fitted on part of the history; "
        "exponential smoothing was used for those months.",
        RuntimeWarning,
        stacklevel=3,
    )
    return simple_exp_smoothing(history)


def arima(history: Sequence[float]) -> float:
    """One-step forecast from ARIMA(1,1,1) fitted with statsmodels.

    Falls back to simple exponential smoothing when the history is too short
    to fit, the fit fails, or the forecast is not finite (e.g. an all-zero
    history). Convergence warnings propagate so the backtest report records them.
    """
    if not history:
        raise ValueError("ARIMA needs at least one observation")
    if len(history) < ARIMA_MIN_TRAIN:
        return _arima_fallback(history)
    try:
        model: Any = ARIMA(
            np.asarray(history, dtype=float), order=ARIMA_ORDER, trend="n"
        )
        forecast = cast(npt.NDArray[np.float64], model.fit().forecast(1))
        value = float(forecast[0])
    except (ValueError, np.linalg.LinAlgError):
        return _arima_fallback(history)
    return value if math.isfinite(value) else _arima_fallback(history)


# --------------------------------------------------------------------------- #
# Short-term operating cashflow cone (Forecasting v2, §4.5.1)
# --------------------------------------------------------------------------- #
# The (p,d,q)(P,D,Q,s) orders are chosen by app/scripts/tune_cone.py, which
# minimises MASE over a walk-forward backtest. The candidate space deliberately
# excludes any configuration with seasonal differencing (D == 1): over the
# weekly cycle the ledger is already stationary enough that a seasonal
# difference only adds variance, and the specification requires D=1 to be
# dropped from the search.
ARIMA_DAILY_ORDER = (2, 1, 1)
SEASONAL_PERIOD = 7  # weekly seasonality
SEASONAL_ORDER = (1, 0, 0, 7)  # D=0: seasonal differencing is excluded
CONE_MIN_OBS = 21  # below this the ARIMA/SARIMAX fit is replaced by SES
CONE_BACKTEST_ORIGINS = 30  # walk-forward origins behind the telemetry (was 5)
CONE_WALK_FORWARD_MIN_TRAIN = 21  # shortest training window in the cone backtest

# Calendar regressors (spec B/D): a monthly Fourier basis plus dedicated
# rent/payroll anchor dummies, so the model can see the day-of-month cycle that
# a period-7 seasonal term cannot represent on its own.
MONTH_CYCLE_DAYS = 30.4375  # mean Gregorian month length, in days
MONTH_HARMONICS = 2  # Fourier harmonics of the ~monthly cycle
ANCHOR_DAYS = (1, 25)  # rent (1st) and payroll (25th)


@dataclass(frozen=True)
class DailySeries:
    """Net operating cashflow in integer cents, one value per consecutive day."""

    dates: tuple[dt.date, ...]  # oldest first, no gaps
    values: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.dates) != len(self.values):
            raise ValueError("dates and values must have the same length")

    def __len__(self) -> int:
        return len(self.values)

    @property
    def first_day(self) -> dt.date | None:
        """The logging anchor of the series, or None when empty."""
        return self.dates[0] if self.dates else None


def day_range(start: dt.date, end: dt.date) -> list[dt.date]:
    """Every day from `start` to `end` inclusive; empty when start is after end."""
    if start > end:
        return []
    return [
        start + dt.timedelta(days=offset) for offset in range((end - start).days + 1)
    ]


def build_daily_series(
    totals: Mapping[dt.date, int], start: dt.date, end: dt.date
) -> DailySeries:
    """Complete the day grid from `start` to `end`; days with no flow are zeros.

    Days before `start` or after `end` are ignored, mirroring the monthly builder.
    """
    days = day_range(start, end)
    return DailySeries(
        dates=tuple(days),
        values=tuple(totals.get(day, 0) for day in days),
    )


def calendar_regressors(dates: Sequence[dt.date]) -> npt.NDArray[np.float64]:
    """Day-of-month exogenous regressors for the daily cone (spec B/D).

    A small Fourier basis models the smooth within-month cycle (billing runs,
    paydays) and two anchor dummies isolate the recurring rent (1st) and payroll
    (25th) spikes that dominate the net operating-cashflow series. The columns
    are a pure function of the calendar date, so the regressors for a future
    horizon are always known in advance and no transaction amount is read here.
    """
    day = np.asarray([d.day for d in dates], dtype=float)
    columns: list[npt.NDArray[np.float64]] = []
    for harmonic in range(1, MONTH_HARMONICS + 1):
        angle = 2.0 * math.pi * harmonic * day / MONTH_CYCLE_DAYS
        columns.append(np.sin(angle))
        columns.append(np.cos(angle))
    for anchor in ANCHOR_DAYS:
        columns.append((day == anchor).astype(float))
    return np.column_stack(columns)


@dataclass(frozen=True)
class ForecastCone:
    """A point forecast with 80% and 95% confidence bands plus fit telemetry."""

    model_name: str  # 'sarimax' | 'arima' | 'ses'
    order: tuple[int, int, int]
    seasonal_order: tuple[int, int, int, int] | None
    aic: float | None
    pvalue: float | None
    metrics: ErrorMetrics | None  # walk-forward telemetry; None when too short
    mean: tuple[float, ...]
    ci80_low: tuple[float, ...]
    ci80_high: tuple[float, ...]
    ci95_low: tuple[float, ...]
    ci95_high: tuple[float, ...]


def _seasonal_order(seasonality: bool, n_obs: int) -> tuple[int, int, int, int]:
    """Weekly seasonal order when asked for and enough history exists, else none."""
    if seasonality and n_obs >= 2 * SEASONAL_PERIOD:
        return SEASONAL_ORDER
    return (0, 0, 0, 0)


def _sarimax_model(
    values: npt.NDArray[np.float64],
    seasonal: tuple[int, int, int, int],
    exog: npt.NDArray[np.float64] | None,
) -> Any:
    """Build the SARIMAX model shared by the cone fit and the backtest.

    statsmodels ships no type information, so the returned model is Unknown to
    the type checker; every attribute read from it is cast at the read site.
    """
    return SARIMAX(
        values,
        exog=exog,
        order=ARIMA_DAILY_ORDER,
        seasonal_order=seasonal,
        trend="n",
        enforce_stationarity=False,
        enforce_invertibility=False,
    )


def _fit_sarimax(
    values: npt.NDArray[np.float64],
    seasonality: bool,
    exog: npt.NDArray[np.float64] | None,
) -> tuple[Any, tuple[int, int, int, int]]:
    """Fit the cone spec with optional weekly seasonality; return fit + orders."""
    seasonal = _seasonal_order(seasonality, len(values))
    model = _sarimax_model(values, seasonal, exog)
    return model.fit(disp=False), seasonal


def _walk_forward_metrics(
    values: npt.NDArray[np.float64],
    dates: Sequence[dt.date] | None,
    seasonality: bool,
    origins: int = CONE_BACKTEST_ORIGINS,
) -> ErrorMetrics | None:
    """Refit the cone spec at each of the last `origins` days and score it.

    This is the robust telemetry behind ``ErrorMetrics``: the headline central
    statistic is the *median* absolute error (reported with its IQR), not a
    mean, so one rent/payroll spike month cannot swing the reported accuracy.
    MAPE is dropped automatically for the signed net series. Returns ``None``
    when there is not enough history to fit even one origin.
    """
    n = len(values)
    if n < origins + ARIMA_MIN_TRAIN:
        return None
    regressors = calendar_regressors(dates) if dates is not None else None
    actuals: list[float] = []
    forecasts: list[float] = []
    for step in range(origins, 0, -1):
        cut = n - step
        train = values[:cut]
        actual = float(values[cut])
        train_exog = regressors[:cut] if regressors is not None else None
        future_exog = regressors[cut : cut + 1] if regressors is not None else None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                seasonal = _seasonal_order(seasonality, len(train))
                model = _sarimax_model(train, seasonal, train_exog)
                fitted = model.fit(disp=False)
                if future_exog is not None:
                    forecast = fitted.get_forecast(steps=1, exog=future_exog)
                else:
                    forecast = fitted.get_forecast(steps=1)
                predicted = float(forecast.predicted_mean[0])
        except (ValueError, np.linalg.LinAlgError):
            continue
        if not math.isfinite(predicted):
            continue
        actuals.append(actual)
        forecasts.append(predicted)
    if not actuals:
        return None
    return compute_error_metrics(actuals, forecasts, origins=len(actuals))


def _fallback_cone(values: npt.NDArray[np.float64], horizon: int) -> ForecastCone:
    """Flat SES-style forecast with normally-widening bands on a sparse history."""
    if len(values) == 0:
        level, sigma = 0.0, 0.0
    else:
        window = values[-min(len(values), 14) :]
        level = float(statistics.fmean(window))
        sigma = float(np.std(values)) if len(values) > 1 else 0.0
    spread = [sigma * math.sqrt(step + 1) for step in range(horizon)]
    z80, z95 = 1.2816, 1.9600
    return ForecastCone(
        model_name="ses",
        order=ARIMA_DAILY_ORDER,
        seasonal_order=None,
        aic=None,
        pvalue=None,
        metrics=None,
        mean=tuple(level for _ in range(horizon)),
        ci80_low=tuple(level - z80 * s for s in spread),
        ci80_high=tuple(level + z80 * s for s in spread),
        ci95_low=tuple(level - z95 * s for s in spread),
        ci95_high=tuple(level + z95 * s for s in spread),
    )


def forecast_cone(
    values: Sequence[float],
    horizon: int,
    *,
    seasonality: bool = True,
    dates: Sequence[dt.date] | None = None,
) -> ForecastCone:
    """Fit ARIMA/SARIMAX and return `horizon` steps of mean and CI bands.

    ``dates`` are the calendar dates of ``values`` and drive the day-of-month
    exogenous regressors (spec B); when omitted the model fits without exog, so
    calendar-agnostic callers still work. Consumes amounts by day only; no
    classification field is read. A sparse or unfittable history degrades to a
    flat SES forecast with widening bands.
    """
    y = np.asarray(values, dtype=float)
    if len(y) < CONE_MIN_OBS:
        return _fallback_cone(y, horizon)
    if dates is not None and len(dates) != len(y):
        raise ValueError("dates and values must have the same length")
    regressors = calendar_regressors(dates) if dates is not None else None
    try:
        result, seasonal = _fit_sarimax(y, seasonality, regressors)
        if dates is not None:
            future_dates = [
                dates[-1] + dt.timedelta(days=step) for step in range(1, horizon + 1)
            ]
            forecast = result.get_forecast(
                steps=horizon, exog=calendar_regressors(future_dates)
            )
        else:
            forecast = result.get_forecast(steps=horizon)
        mean = np.asarray(forecast.predicted_mean, dtype=float)
        if not np.all(np.isfinite(mean)):
            raise ValueError("non-finite forecast")
        ci80 = np.asarray(forecast.conf_int(alpha=0.20), dtype=float)
        ci95 = np.asarray(forecast.conf_int(alpha=0.05), dtype=float)
        aic_raw = float(result.aic)
        pvalue_raw = float(np.nanmax(np.asarray(result.pvalues, dtype=float)))
    except (ValueError, np.linalg.LinAlgError):
        return _fallback_cone(y, horizon)
    seasonal_used = seasonal if seasonal != (0, 0, 0, 0) else None
    return ForecastCone(
        model_name="sarimax" if seasonal_used else "arima",
        order=ARIMA_DAILY_ORDER,
        seasonal_order=seasonal_used,
        aic=round(aic_raw, 2) if math.isfinite(aic_raw) else None,
        pvalue=round(pvalue_raw, 4) if math.isfinite(pvalue_raw) else None,
        metrics=_walk_forward_metrics(y, dates, seasonality),
        mean=tuple(float(v) for v in mean),
        ci80_low=tuple(float(v) for v in ci80[:, 0]),
        ci80_high=tuple(float(v) for v in ci80[:, 1]),
        ci95_low=tuple(float(v) for v in ci95[:, 0]),
        ci95_high=tuple(float(v) for v in ci95[:, 1]),
    )
