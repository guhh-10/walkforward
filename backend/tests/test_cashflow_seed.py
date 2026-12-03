"""Validation suite for the expanded cashflow seed and the forecast harness.

Covers the checks the task calls for before the expanded ledger is trusted:
determinism, formatting / temporal alignment, scenario coverage
(peak, off-peak, anomalous events), companion metadata, DB persistence, and the
before/after forecast-error gates that justify the expansion.
"""

import datetime as dt
from collections import Counter, defaultdict

import pytest
from app.database.seed import DEFAULT_CATEGORIES
from app.models import Transaction
from app.scripts import evaluate_forecast, seed_cashflow
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

TODAY = dt.date.today()
MONTHS = seed_cashflow.HISTORY_MONTHS
CURRENT_MONTH = (TODAY.year, TODAY.month)


def _ledger_months() -> set[tuple[int, int]]:
    """The (year, month) pairs the ledger is meant to span."""
    end = TODAY.year * 12 + TODAY.month - 1
    return {((end - i) // 12, (end - i) % 12 + 1) for i in range(MONTHS)}


@pytest.fixture(scope="module")
def rows() -> list[seed_cashflow.LedgerRow]:
    return seed_cashflow.generate_rows(TODAY, MONTHS)


@pytest.fixture(scope="module")
def monthly() -> tuple[dict, dict]:
    base = evaluate_forecast.evaluate_monthly(
        evaluate_forecast.baseline_rows(TODAY), TODAY
    )
    exp = evaluate_forecast.evaluate_monthly(
        evaluate_forecast.expanded_rows(TODAY), TODAY
    )
    return base, exp


def _outflow_backtest(rows: list[seed_cashflow.LedgerRow]) -> dict:
    """The daily-outflow cone backtest the harness gates on (see evaluate_forecast)."""
    series = evaluate_forecast.daily_outflow_series(rows, TODAY)
    return evaluate_forecast._daily_walk_forward(
        series, evaluate_forecast.DAILY_ORIGINS, eps=1.0
    )


@pytest.fixture(scope="module")
def daily() -> dict:
    return _outflow_backtest(evaluate_forecast.expanded_rows(TODAY))


# ---------- determinism ----------
def test_generation_is_deterministic(rows: list[seed_cashflow.LedgerRow]) -> None:
    assert seed_cashflow.generate_rows(TODAY, MONTHS) == rows


def test_seed_changes_the_ledger() -> None:
    a = seed_cashflow.generate_rows(TODAY, MONTHS, seed=7)
    b = seed_cashflow.generate_rows(TODAY, MONTHS, seed=8)
    assert a != b


# ---------- formatting + temporal alignment ----------
def test_rows_are_sorted_and_never_future_dated(
    rows: list[seed_cashflow.LedgerRow],
) -> None:
    dates = [row.date for row in rows]
    assert dates == sorted(dates)
    assert max(dates) <= TODAY


def test_rows_cover_every_month_in_the_span(
    rows: list[seed_cashflow.LedgerRow],
) -> None:
    assert {(row.date.year, row.date.month) for row in rows} == _ledger_months()
    assert rows[0].date.day == 1  # rent anchors the first month


def test_every_row_is_well_formed(rows: list[seed_cashflow.LedgerRow]) -> None:
    for row in rows:
        assert row.type in ("income", "expense")
        assert isinstance(row.amount_cents, int)
        assert row.amount_cents > 0
        assert row.fee_cents >= 0
        assert row.status in ("CLEARED", "PENDING")
        assert row.account_kind in ("checking", "credit", "savings", "brokerage")
        assert 0 <= row.txn_time.hour <= 23
        assert 0 <= row.txn_time.minute <= 59
        assert row.description and row.category and row.segment


def test_categories_match_seeded_defaults(rows: list[seed_cashflow.LedgerRow]) -> None:
    seeded = {
        (kind, name) for kind, names in DEFAULT_CATEGORIES.items() for name in names
    }
    assert {(row.type, row.category) for row in rows} <= seeded


def test_extends_history_beyond_the_degraded_tier(
    rows: list[seed_cashflow.LedgerRow],
) -> None:
    complete = {(row.date.year, row.date.month) for row in rows} - {CURRENT_MONTH}
    assert len(complete) >= 12  # SES needs >=6 months, ARIMA >=12


# ---------- scenario coverage ----------
def test_peak_and_offpeak_seasonality(rows: list[seed_cashflow.LedgerRow]) -> None:
    spend: dict[int, int] = defaultdict(int)
    count: Counter[int] = Counter()
    for row in rows:
        if row.type == "expense":
            spend[row.date.month] += row.amount_cents
            count[row.date.month] += 1
    mean = {month: spend[month] / count[month] for month in spend}
    assert mean[12] > mean[2]  # holiday peak vs winter lull
    assert mean[11] > mean[2]


def test_seasonality_helpers_are_well_shaped() -> None:
    assert seed_cashflow.seasonal_demand(12) > seed_cashflow.seasonal_demand(4)
    assert seed_cashflow.seasonal_demand(2) < seed_cashflow.seasonal_demand(4)
    assert seed_cashflow.utility_weather(1) > seed_cashflow.utility_weather(5)
    assert seed_cashflow.utility_weather(7) > seed_cashflow.utility_weather(5)


def test_covers_anomalous_events(rows: list[seed_cashflow.LedgerRow]) -> None:
    anomalies = [row for row in rows if row.segment == "anomaly"]
    assert anomalies
    assert {row.type for row in anomalies} == {"income", "expense"}
    assert max(row.amount_cents for row in anomalies) >= 800_00  # large one-off


def test_recurring_items_anchor_complete_months(
    rows: list[seed_cashflow.LedgerRow],
) -> None:
    complete = _ledger_months() - {CURRENT_MONTH}

    rent = {
        (row.date.year, row.date.month): row.date.day
        for row in rows
        if row.description == "Bayview Apartments rent"
    }
    assert all(rent.get(month) == 1 for month in complete)

    subs: dict[str, set[tuple[int, int]]] = defaultdict(set)
    for row in rows:
        if row.segment == "subscription":
            subs[row.description].add((row.date.year, row.date.month))
    for description in (
        "Netflix subscription",
        "Spotify Premium",
        "iCloud storage",
        "ChatGPT Plus",
    ):
        assert complete <= subs[description]

    salary = {
        (row.date.year, row.date.month, row.date.day)
        for row in rows
        if row.category == "Salary" and row.type == "income"
    }
    assert all((year, month, 25) in salary for year, month in complete)


# ---------- companion metadata ----------
def test_market_factors_align_and_are_deterministic() -> None:
    factors = seed_cashflow.market_factors(TODAY, MONTHS)
    assert len(factors) == MONTHS
    assert {factor.month for factor in factors} == {
        f"{year:04d}-{month:02d}" for year, month in _ledger_months()
    }
    assert factors == seed_cashflow.market_factors(TODAY, MONTHS)
    for factor in factors:
        assert factor.inflation_index > 0
        assert factor.consumer_confidence_index > 0
        assert factor.seasonal_demand_index > 0
        assert factor.fuel_price_index > 0
        assert factor.retail_sales_index > 0


def test_segment_specs_are_well_formed() -> None:
    segments = seed_cashflow.SEGMENTS
    assert len({spec.segment for spec in segments}) == len(segments)
    for spec in segments:
        assert 0.0 <= spec.predictability <= 1.0
        assert spec.description


# ---------- persistence ----------
def test_insert_persists_every_row(
    session_factory: sessionmaker[Session], rows: list[seed_cashflow.LedgerRow]
) -> None:
    with session_factory() as db:
        count = seed_cashflow._insert(db, rows)
        stored = db.scalar(select(func.count()).select_from(Transaction))
    assert count == len(rows)
    assert stored == len(rows)


def test_reseeding_is_idempotent(
    session_factory: sessionmaker[Session], rows: list[seed_cashflow.LedgerRow]
) -> None:
    with session_factory() as db:
        seed_cashflow._insert(db, rows)
        seed_cashflow._reset_transactions(db)
        count = seed_cashflow._insert(db, rows)
        stored = db.scalar(select(func.count()).select_from(Transaction))
    assert count == len(rows)
    assert stored == len(rows)


# ---------- forecast-error gates ----------
def test_expanded_seed_unlocks_higher_model_tiers(
    monthly: tuple[dict, dict],
) -> None:
    base, exp = monthly
    assert {"ses", "arima"} <= set(exp["models_available"])
    assert exp["months"] > base["months"]


def test_monthly_error_drops_below_thresholds(monthly: tuple[dict, dict]) -> None:
    base, exp = monthly
    b = base["selected_metrics"]
    e = exp["selected_metrics"]
    thresholds = evaluate_forecast.THRESHOLDS
    assert e["mape"] <= thresholds["monthly_mape_max_pct"]
    assert abs(e["bias_pct"]) <= thresholds["monthly_bias_max_abs_pct"]
    assert e["mape"] < b["mape"]
    assert e["rmse"] < b["rmse"]
    assert abs(e["bias_pct"]) < abs(b["bias_pct"])


def test_daily_outflow_error_drops_below_threshold(daily: dict) -> None:
    exp = daily
    exp_wape = exp["wape"]
    assert exp_wape is not None
    assert exp_wape <= evaluate_forecast.THRESHOLDS["daily_outflow_wape_max_pct"]
    # MASE < 1 means the cone beats a lag-1 random walk on this series.
    assert exp["mase"] is not None
    assert exp["mase"] < 1.0
    # The outflow series is strictly positive, so MAPE is well defined here.
    assert exp["mape"] is not None
