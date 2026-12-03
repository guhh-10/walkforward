"""Canonical forecast-error metrics shared by the monthly and daily models.

One definition per metric, so every model variant is scored the same way:

- ``mae``  — mean absolute error, in the series' own units.
- ``rmse`` — root mean squared error, in the series' own units.
- ``mape`` — mean absolute percentage error, percent. **Only valid for a
  strictly positive series**; it is undefined whenever an actual is (near) zero
  and meaningless when the series changes sign. Guard callers with
  ``series_changes_sign`` and simply do not report MAPE for such a series.
- ``smape`` — symmetric MAPE, percent. Bounded and defined even when an actual
  is zero, but still biased for signed series.
- ``wape``  — weighted absolute percentage error, percent. Uses the total
  absolute actuals as the denominator, so it stays stable for spiky, near-zero
  data.
- ``mase``  — mean absolute scaled error: ``mae`` divided by the mean absolute
  first difference of the series (the lag-1 naive scale). Scale-free and finite
  for signed series; ``< 1`` means the model beats a random walk.

All functions operate on plain sequences of floats and validate that the two
inputs line up. Amounts may be in any consistent unit (the app passes cents).
"""

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

ZERO_EPS = 1e-9


def _check_pairs(actuals: Sequence[float], forecasts: Sequence[float]) -> None:
    if len(actuals) != len(forecasts):
        raise ValueError("actuals and forecasts must have the same length")
    if not actuals:
        raise ValueError("at least one actual/forecast pair is required")


def mae(actuals: Sequence[float], forecasts: Sequence[float]) -> float:
    """Mean absolute error."""
    _check_pairs(actuals, forecasts)
    return statistics.fmean(abs(a - f) for a, f in zip(actuals, forecasts, strict=True))


def rmse(actuals: Sequence[float], forecasts: Sequence[float]) -> float:
    """Root mean squared error."""
    _check_pairs(actuals, forecasts)
    squared = ((a - f) ** 2 for a, f in zip(actuals, forecasts, strict=True))
    return math.sqrt(statistics.fmean(squared))


def mape(
    actuals: Sequence[float], forecasts: Sequence[float], eps: float = ZERO_EPS
) -> tuple[float | None, int]:
    """Mean absolute percentage error, skipping points whose actual is ~0.

    Returns ``(percent or None, number of excluded points)``. This is the only
    metric that needs a positive denominator; do not use it on a series that
    changes sign (see the module docstring).
    """
    _check_pairs(actuals, forecasts)
    errors = [
        abs(a - f) / abs(a)
        for a, f in zip(actuals, forecasts, strict=True)
        if abs(a) > eps
    ]
    excluded = len(actuals) - len(errors)
    return (statistics.fmean(errors) * 100 if errors else None), excluded


def smape(actuals: Sequence[float], forecasts: Sequence[float]) -> float:
    """Symmetric mean absolute percentage error, percent, in ``[0, 200]``."""
    _check_pairs(actuals, forecasts)
    terms = [
        2 * abs(a - f) / (abs(a) + abs(f))
        for a, f in zip(actuals, forecasts, strict=True)
        if abs(a) + abs(f) > ZERO_EPS
    ]
    return statistics.fmean(terms) * 100 if terms else 0.0


def wape(actuals: Sequence[float], forecasts: Sequence[float]) -> float:
    """Weighted absolute percentage error, percent: Σ|err| / Σ|actual|.

    Well behaved for spiky series that cross zero, unlike MAPE.
    """
    _check_pairs(actuals, forecasts)
    denom = sum(abs(a) for a in actuals)
    if denom <= ZERO_EPS:
        return 0.0
    numer = sum(abs(a - f) for a, f in zip(actuals, forecasts, strict=True))
    return numer / denom * 100


def naive_scale(values: Sequence[float], lag: int = 1) -> float:
    """Mean absolute ``lag``-step difference — the denominator MASE scales by."""
    if lag < 1:
        raise ValueError("lag must be at least 1")
    if len(values) <= lag:
        return 0.0
    diffs = [abs(values[i] - values[i - lag]) for i in range(lag, len(values))]
    return statistics.fmean(diffs) if diffs else 0.0


def mase(
    actuals: Sequence[float], forecasts: Sequence[float], *, scale: float
) -> float | None:
    """Mean absolute scaled error: ``mae`` / ``scale``.

    ``scale`` is the naive model's MAE (see ``naive_scale``). Returns ``None``
    when the scale is zero (a constant series), where MASE is undefined.
    """
    _check_pairs(actuals, forecasts)
    if scale <= ZERO_EPS:
        return None
    return mae(actuals, forecasts) / scale


def median_absolute_error(
    actuals: Sequence[float], forecasts: Sequence[float]
) -> float:
    """Median of |actual - forecast| — the robust counterpart of MAE."""
    _check_pairs(actuals, forecasts)
    return statistics.median(
        abs(a - f) for a, f in zip(actuals, forecasts, strict=True)
    )


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile (``q`` in ``[0, 100]``); 0.0 when empty."""
    if not values:
        return 0.0
    return float(np.percentile(np.asarray(values, dtype=float), q))


def series_changes_sign(values: Sequence[float], eps: float = ZERO_EPS) -> bool:
    """True when the series has a point above ``+eps`` and one below ``-eps``.

    MAPE must not be reported for such a series; this is the guard the API and
    the backtest harness use to decide that.
    """
    return any(v > eps for v in values) and any(v < -eps for v in values)


@dataclass(frozen=True)
class ErrorMetrics:
    """A consistent metric bundle, every variant scored the same way."""

    n: int
    origins: int
    mae: float
    rmse: float
    smape: float
    wape: float
    mase: float | None
    mape: float | None  # None whenever the series changes sign
    mape_excluded: int
    changes_sign: bool
    abs_error_median: float
    abs_error_p25: float
    abs_error_p75: float
    naive_scale: float


def compute_error_metrics(
    actuals: Sequence[float], forecasts: Sequence[float], *, origins: int | None = None
) -> ErrorMetrics:
    """Compute the standard bundle, omitting MAPE for a sign-changing series."""
    _check_pairs(actuals, forecasts)
    signs = series_changes_sign(actuals)
    if signs:
        mape_value, excluded = None, len(actuals)
    else:
        mape_value, excluded = mape(actuals, forecasts)
    scale = naive_scale(actuals, lag=1)
    abs_errors = [abs(a - f) for a, f in zip(actuals, forecasts, strict=True)]
    return ErrorMetrics(
        n=len(actuals),
        origins=origins if origins is not None else len(actuals),
        mae=mae(actuals, forecasts),
        rmse=rmse(actuals, forecasts),
        smape=smape(actuals, forecasts),
        wape=wape(actuals, forecasts),
        mase=mase(actuals, forecasts, scale=scale),
        mape=mape_value,
        mape_excluded=excluded,
        changes_sign=signs,
        abs_error_median=statistics.median(abs_errors),
        abs_error_p25=percentile(abs_errors, 25),
        abs_error_p75=percentile(abs_errors, 75),
        naive_scale=scale,
    )
