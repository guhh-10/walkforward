import datetime as dt
import math
import random
import warnings

import pytest
from app.ml.backtesting import select_best, walk_forward
from app.ml.forecasting import (
    ANCHOR_DAYS,
    MONTH_HARMONICS,
    arima,
    calendar_regressors,
    candidate_models,
    forecast_cone,
    moving_average,
    naive,
    simple_exp_smoothing,
)


def noisy_level(n: int = 36, level: float = 1000.0, sd: float = 100.0) -> list[float]:
    rng = random.Random(42)
    return [level + rng.gauss(0, sd) for _ in range(n)]


# ---------- candidate forecasters ----------
def test_naive_repeats_the_last_month() -> None:
    assert naive([5.0, 7.0, 9.0]) == 9.0
    with pytest.raises(ValueError):
        naive([])


def test_moving_average_uses_the_last_k_or_what_exists() -> None:
    ma3 = moving_average(3)
    assert ma3([1.0, 2.0, 3.0, 10.0]) == pytest.approx(5.0)  # mean of 2, 3, 10
    assert ma3([4.0, 6.0]) == pytest.approx(5.0)  # fewer than 3 months so far
    with pytest.raises(ValueError):
        ma3([])
    with pytest.raises(ValueError):
        moving_average(0)


def test_ses_of_a_constant_series_is_that_constant() -> None:
    assert simple_exp_smoothing([700.0] * 8) == pytest.approx(700.0)


def test_ses_with_one_observation_returns_it() -> None:
    assert simple_exp_smoothing([123.0]) == 123.0
    with pytest.raises(ValueError):
        simple_exp_smoothing([])


def test_ses_tracks_a_step_change_without_lag() -> None:
    """A step is fitted with alpha at its upper bound, so SES collapses to naive.

    statsmodels minimises the in-sample one-step SSE, and on a pure step that is
    achieved by tracking immediately (alpha = 1). The pre-step months cost
    nothing, so nothing pulls alpha back down.
    """
    series = [100.0] * 6 + [200.0] * 6
    assert simple_exp_smoothing(series) == pytest.approx(naive(series))


def test_ses_is_deterministic() -> None:
    series = noisy_level(20)
    assert simple_exp_smoothing(series) == simple_exp_smoothing(series)


def test_arima_is_finite_and_deterministic() -> None:
    series = noisy_level(24)
    first = arima(series)
    assert math.isfinite(first)
    assert first == arima(series)


def test_arima_falls_back_to_ses_on_short_history() -> None:
    short = [100.0, 120.0, 90.0, 110.0]
    with pytest.warns(RuntimeWarning, match="exponential smoothing"):
        assert arima(short) == pytest.approx(simple_exp_smoothing(short))
    with pytest.raises(ValueError):
        arima([])


def test_arima_survives_a_constant_or_zero_history() -> None:
    for series in ([0.0] * 14, [500.0] * 14):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            assert math.isfinite(arima(series))


def test_arima_runs_in_the_backtest() -> None:
    report = walk_forward(noisy_level(18), {"arima": arima}, min_train=1, min_origins=2)
    assert report.models["arima"].metrics.mae >= 0


# ---------- candidate set ----------
def test_candidate_set_depends_on_history_length() -> None:
    assert list(candidate_models(3)) == ["naive", "ma3"]
    assert list(candidate_models(5)) == ["naive", "ma3"]
    assert list(candidate_models(6)) == ["naive", "ma3", "ses"]
    assert list(candidate_models(11)) == ["naive", "ma3", "ses"]
    assert list(candidate_models(12)) == ["naive", "ma3", "ses", "arima"]


# ---------- behaviour on synthetic data ----------
def test_ses_and_ma_beat_naive_on_noisy_level_data() -> None:
    report = walk_forward(
        noisy_level(), candidate_models(36), min_train=1, min_origins=2
    )
    naive_mae = report.models["naive"].metrics.mae
    assert report.models["ses"].metrics.mae < naive_mae
    assert report.models["ma3"].metrics.mae < naive_mae
    assert select_best(report) in {"ses", "ma3"}


def test_backtest_works_from_a_single_training_month() -> None:
    report = walk_forward(
        [100.0, 110.0, 105.0], candidate_models(3), min_train=1, min_origins=2
    )
    assert report.n_origins == 2
    assert set(report.models) == {"naive", "ma3"}


# ---------- daily cone (Forecasting v2, §4.5.1) ----------
def _daily_signed_series(n: int = 120) -> tuple[list[float], list[dt.date]]:
    """A rent/payroll-shaped signed net series over consecutive days."""
    start = dt.date(2025, 1, 1)
    dates = [start + dt.timedelta(days=offset) for offset in range(n)]
    values: list[float] = []
    for day in dates:
        if day.day == 1:
            values.append(-200_000.0)  # rent lands on the first
        elif day.day == 25:
            values.append(700_000.0)  # payroll lands on the 25th
        else:
            values.append(-5_000.0 + (day.day * 13) % 97)
    return values, dates


def test_calendar_regressors_shape_and_anchor_dummies() -> None:
    dates = [dt.date(2025, 3, day) for day in (1, 15, 25)]
    exog = calendar_regressors(dates)
    assert exog.shape == (3, 2 * MONTH_HARMONICS + len(ANCHOR_DAYS))
    # The two trailing columns are the day-1 (rent) and day-25 (payroll) anchors.
    assert exog[0, -2] == 1.0 and exog[0, -1] == 0.0
    assert exog[2, -2] == 0.0 and exog[2, -1] == 1.0
    assert exog[1, -2] == 0.0 and exog[1, -1] == 0.0


def test_forecast_cone_reports_robust_metrics_on_a_signed_series() -> None:
    values, dates = _daily_signed_series()
    cone = forecast_cone(values, 10, dates=dates)
    assert cone.model_name in {"sarimax", "arima"}
    assert len(cone.mean) == 10
    metrics = cone.metrics
    assert metrics is not None
    assert metrics.changes_sign is True  # the net series crosses zero
    assert metrics.mape is None  # MAPE is withheld for a sign-changing series
    assert metrics.mase is not None
    assert metrics.wape >= 0.0
    assert metrics.abs_error_p25 <= metrics.abs_error_median
    assert metrics.abs_error_median <= metrics.abs_error_p75


def test_forecast_cone_bands_are_ordered() -> None:
    values, dates = _daily_signed_series()
    cone = forecast_cone(values, 15, dates=dates)
    for index in range(15):
        assert cone.ci95_low[index] <= cone.ci80_low[index]
        assert cone.ci80_low[index] <= cone.ci80_high[index]
        assert cone.ci80_high[index] <= cone.ci95_high[index]


def test_forecast_cone_is_deterministic() -> None:
    values, dates = _daily_signed_series()
    first = forecast_cone(values, 8, dates=dates)
    second = forecast_cone(values, 8, dates=dates)
    assert first.mean == second.mean
    assert first.metrics == second.metrics


def test_forecast_cone_falls_back_on_a_short_history() -> None:
    cone = forecast_cone([10.0, -5.0] * 5, 5)  # 10 days, below CONE_MIN_OBS
    assert cone.model_name == "ses"
    assert cone.metrics is None
    assert len(cone.mean) == 5


def test_forecast_cone_rejects_mismatched_dates() -> None:
    with pytest.raises(ValueError):
        forecast_cone([1.0] * 30, 5, dates=[dt.date(2025, 1, 1)])
