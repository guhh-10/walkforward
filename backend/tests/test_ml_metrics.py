import math

import pytest
from app.ml.backtesting import compute_metrics, mae, mape, rmse
from app.ml.metrics import (
    ErrorMetrics,
    compute_error_metrics,
    mase,
    naive_scale,
    series_changes_sign,
    smape,
    wape,
)


def test_mae_and_rmse_known_answers() -> None:
    actuals = [10.0, 20.0, 30.0]
    forecasts = [12.0, 18.0, 33.0]  # errors: 2, 2, 3
    assert mae(actuals, forecasts) == pytest.approx(7 / 3)
    assert rmse(actuals, forecasts) == pytest.approx(math.sqrt((4 + 4 + 9) / 3))


def test_mape_known_answer() -> None:
    value, excluded = mape([100.0, 200.0], [110.0, 180.0])  # 10% and 10%
    assert value == pytest.approx(10.0)
    assert excluded == 0


def test_mape_skips_zero_actuals_and_counts_them() -> None:
    value, excluded = mape([0.0, 100.0, 0.0, 50.0], [5.0, 90.0, 1.0, 55.0])
    assert value == pytest.approx(10.0)  # only 10% and 10% count
    assert excluded == 2


def test_mape_is_none_when_every_actual_is_zero() -> None:
    value, excluded = mape([0.0, 0.0], [1.0, 2.0])
    assert value is None
    assert excluded == 2


def test_metrics_reject_empty_or_mismatched_input() -> None:
    with pytest.raises(ValueError):
        mae([], [])
    with pytest.raises(ValueError):
        rmse([1.0], [1.0, 2.0])


def test_perfect_forecast_has_zero_error() -> None:
    m = compute_metrics([5.0, 6.0], [5.0, 6.0])
    assert (m.mae, m.rmse, m.mape) == (0.0, 0.0, 0.0)


# ---------- MASE / WAPE / sMAPE ----------
def test_wape_is_total_error_over_total_actual() -> None:
    # |errors| sum to 20; |actuals| sum to 300.
    assert wape([100.0, 200.0], [110.0, 190.0]) == pytest.approx(20 / 300 * 100)


def test_wape_is_zero_when_actuals_sum_to_zero() -> None:
    assert wape([0.0, 0.0], [5.0, 5.0]) == 0.0


def test_smape_is_bounded_and_zero_on_a_perfect_forecast() -> None:
    assert smape([100.0, 100.0], [100.0, 100.0]) == 0.0
    assert 0.0 <= smape([0.0, 100.0], [10.0, 90.0]) <= 200.0


def test_naive_scale_is_the_mean_absolute_first_difference() -> None:
    assert naive_scale([1.0, 3.0, 6.0]) == pytest.approx((2 + 3) / 2)


def test_mase_is_mae_over_the_naive_scale() -> None:
    scale = naive_scale([1.0, 3.0, 6.0])  # 2.5
    errors = (1 + 0 + 1) / 3
    assert mase([1.0, 3.0, 6.0], [2.0, 3.0, 5.0], scale=scale) == pytest.approx(
        errors / 2.5
    )


def test_mase_is_none_on_a_constant_series() -> None:
    assert mase([5.0, 5.0, 5.0], [6.0, 6.0, 6.0], scale=naive_scale([5.0] * 3)) is None


def test_mase_below_one_means_beating_a_random_walk() -> None:
    series = [10.0, 12.0, 11.0, 13.0, 12.0]  # a walk
    random_walk = naive_scale(series)
    perfect = mase(series, series, scale=random_walk)
    assert perfect == pytest.approx(0.0)  # a perfect forecast scales to zero


# ---------- the sign-change MAPE guard ----------
def test_series_changes_sign_flags_only_signed_series() -> None:
    assert series_changes_sign([-1.0, 2.0]) is True
    assert series_changes_sign([1.0, 2.0]) is False
    assert series_changes_sign([0.0, 5.0]) is False


def test_compute_error_metrics_withholds_mape_on_a_signed_series() -> None:
    m = compute_error_metrics([-100.0, 200.0, -50.0], [-90.0, 210.0, -40.0])
    assert isinstance(m, ErrorMetrics)
    assert m.changes_sign is True
    assert m.mape is None
    assert m.mape_excluded == 3
    assert m.mase is not None
    assert m.wape > 0.0


def test_compute_error_metrics_keeps_mape_on_a_positive_series() -> None:
    m = compute_error_metrics([100.0, 100.0], [110.0, 90.0])
    assert m.changes_sign is False
    assert m.mape == pytest.approx(10.0)
    assert m.mape_excluded == 0


def test_compute_error_metrics_reports_robust_quantiles() -> None:
    m = compute_error_metrics([0.0, 1.0, 2.0, 3.0, 100.0], [0.0] * 5)
    # |errors| = 0, 1, 2, 3, 100 -> median 2, p25 1, p75 3.
    assert m.abs_error_median == 2.0
    assert m.abs_error_p25 == pytest.approx(1.0)
    assert m.abs_error_p75 == pytest.approx(3.0)
