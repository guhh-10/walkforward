"""Forecasting v2 API: short-term cone, wealth simulation, Monte Carlo, scenarios."""

import datetime as dt

from fastapi.testclient import TestClient

from tests.conftest import CategoryIds

ST = "/api/forecasts/short-term"
WEALTH = "/api/forecasts/wealth/simulate"
MC = "/api/forecasts/monte-carlo"
SCEN = "/api/forecasts/scenarios"
LIFE = "/api/forecasts/life-events"
TXN = "/api/transactions"


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def add_txn(
    client: TestClient,
    cat: CategoryIds,
    day: dt.date,
    amount: float,
    *,
    kind: str = "expense",
    category: str = "Groceries",
) -> None:
    r = client.post(
        TXN,
        json={
            "amount": amount,
            "type": kind,
            "date": day.isoformat(),
            "description": "seed",
            "category_id": cat[kind, category],
        },
    )
    assert r.status_code == 201, r.text


def seed_daily(client: TestClient, cat: CategoryIds, days: int) -> None:
    """One expense a day for `days` days, plus an income every ninth day."""
    today = dt.date.today()
    for offset in range(days, 0, -1):
        day = today - dt.timedelta(days=offset)
        add_txn(client, cat, day, 300 + (offset * 7) % 250)
        if offset % 9 == 0:
            add_txn(client, cat, day, 5000 + offset, kind="income", category="Salary")


def recategorize(
    client: TestClient, cat: CategoryIds, expense_cat: str, income_cat: str
) -> None:
    """Move every transaction to a different category without changing its totals."""
    page = client.get(TXN, params={"page_size": 100}).json()
    for item in page["items"]:
        target = expense_cat if item["type"] == "expense" else income_cat
        r = client.put(
            f"{TXN}/{item['id']}",
            json={
                "amount": item["amount"],
                "type": item["type"],
                "date": item["date"],
                "description": item["description"],
                "category_id": cat[item["type"], target],
            },
        )
        assert r.status_code == 200, r.text


def simulate(client: TestClient, **overrides: object) -> dict:
    payload: dict = {"monthly_savings": 1800, "annual_return_pct": 7.0}
    payload.update(overrides)
    r = client.post(WEALTH, json=payload)
    assert r.status_code == 200, r.text
    return r.json()


def monte_carlo(client: TestClient, **overrides: object) -> dict:
    payload: dict = {
        "starting_net_worth": 250_000,
        "monthly_savings": 1800,
        "annual_return_pct": 7.0,
        "runs": 300,
    }
    payload.update(overrides)
    r = client.post(MC, json=payload)
    assert r.status_code == 200, r.text
    return r.json()


# --------------------------------------------------------------------------- #
# short-term cashflow cone (§4.5.1)
# --------------------------------------------------------------------------- #
def test_short_term_empty_database_is_insufficient(client: TestClient) -> None:
    r = client.get(ST)
    assert r.status_code == 409
    assert r.json()["code"] == "INSUFFICIENT_DATA"


def test_short_term_too_few_days_is_insufficient(
    client: TestClient, cat: CategoryIds
) -> None:
    seed_daily(client, cat, 5)
    r = client.get(ST)
    assert r.status_code == 409
    assert r.json()["code"] == "INSUFFICIENT_DATA"


def test_short_term_returns_a_cone_with_ordered_bands(
    client: TestClient, cat: CategoryIds
) -> None:
    seed_daily(client, cat, 45)
    r = client.get(ST, params={"horizon_days": 60})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["horizon_days"] == 60
    assert len(body["forecast_series"]) == 60
    assert len(body["observed_series"]) <= 30
    dates = [point["date"] for point in body["forecast_series"]]
    assert dates == sorted(dates)
    assert dates[0] == (dt.date.today() + dt.timedelta(days=1)).isoformat()
    for point in body["forecast_series"]:
        assert point["ci95_low"] <= point["ci80_low"] <= point["ci80_high"]
        assert point["ci80_high"] <= point["ci95_high"]
        assert point["ci95_low"] <= point["mean"] <= point["ci95_high"]


def test_short_term_seasonality_can_be_switched_off(
    client: TestClient, cat: CategoryIds
) -> None:
    seed_daily(client, cat, 45)
    body = client.get(ST, params={"seasonality": "false"}).json()
    assert body["model"] == "arima"
    assert body["seasonal_order"] is None
    assert body["seasonality"] is False


def test_short_term_reports_robust_metrics(
    client: TestClient, cat: CategoryIds
) -> None:
    seed_daily(client, cat, 60)
    body = client.get(ST).json()
    metrics = body["metrics"]
    assert metrics is not None
    assert metrics["origins"] >= 2
    assert metrics["wape"] >= 0.0
    # The net operating-cashflow series crosses zero, so MAPE is withheld.
    assert metrics["changes_sign"] is True
    assert metrics["mape"] is None
    assert metrics["abs_error_p25"] <= metrics["median_abs_error"]
    assert metrics["median_abs_error"] <= metrics["abs_error_p75"]


def test_short_term_rejects_an_out_of_range_horizon(client: TestClient) -> None:
    assert client.get(ST, params={"horizon_days": 5}).status_code == 422
    assert client.get(ST, params={"horizon_days": 181}).status_code == 422


def test_short_term_ignores_which_category_a_transaction_has(
    client: TestClient, cat: CategoryIds
) -> None:
    seed_daily(client, cat, 45)
    before = client.get(ST).json()
    recategorize(client, cat, "Shopping", "Other")
    after = client.get(ST).json()
    before.pop("generated_at")
    after.pop("generated_at")
    assert after == before


# --------------------------------------------------------------------------- #
# wealth simulation (§4.5.2)
# --------------------------------------------------------------------------- #
def test_wealth_simulate_is_ordered_and_computes_inflows(client: TestClient) -> None:
    body = simulate(client, starting_net_worth=100_000, horizon="5Y")
    assert body["horizon_months"] == 60
    assert body["monthly_contribution"] == 1800.0
    assert body["total_net_inflows"] == 108000.0  # 1800 * 60, no income growth
    assert (
        body["projected_net_worth_conservative"]
        <= body["projected_net_worth"]
        <= body["projected_net_worth_optimistic"]
    )
    for point in body["points"]:
        assert point["conservative"] <= point["baseline"] <= point["optimistic"]


def test_wealth_simulate_flat_when_return_and_savings_are_zero(
    client: TestClient,
) -> None:
    body = simulate(
        client,
        starting_net_worth=100_000,
        monthly_savings=0,
        annual_return_pct=0,
        horizon="1Y",
    )
    assert body["projected_net_worth"] == 100_000.0
    assert body["compounded_growth"] == 0.0
    assert all(point["baseline"] == 100_000.0 for point in body["points"])
    assert len(body["points"]) == 2  # today plus one year


def test_wealth_simulate_retirement_horizon_runs_thirty_years(
    client: TestClient,
) -> None:
    body = simulate(client, starting_net_worth=0, horizon="Retirement")
    assert body["horizon_months"] == 360
    assert len(body["points"]) == 31  # one per year, inclusive


def test_wealth_simulate_deducts_enabled_life_events(client: TestClient) -> None:
    event = {
        "name": "Home Downpayment",
        "icon": "",
        "amount": -60_000,
        "event_date": (dt.date.today() + dt.timedelta(days=90)).isoformat(),
    }
    with_event = simulate(
        client,
        starting_net_worth=0,
        include_major_outflows=True,
        life_events=[event],
    )
    without_event = simulate(
        client,
        starting_net_worth=0,
        include_major_outflows=False,
        life_events=[event],
    )
    assert with_event["projected_net_worth"] < without_event["projected_net_worth"]


def test_wealth_simulate_reports_milestone_crossings(client: TestClient) -> None:
    body = simulate(
        client, starting_net_worth=0, monthly_savings=1000, milestone_targets=[10_000]
    )
    assert len(body["milestones"]) == 1
    crossing = body["milestones"][0]
    assert crossing["amount"] == 10_000.0
    assert crossing["name"] == "Hit 10,000"


def test_wealth_simulate_rejects_negative_savings(client: TestClient) -> None:
    r = client.post(WEALTH, json={"monthly_savings": -1, "annual_return_pct": 7})
    assert r.status_code == 422


# --------------------------------------------------------------------------- #
# Monte Carlo stress test (§4.5.3)
# --------------------------------------------------------------------------- #
def test_monte_carlo_is_deterministic_and_ordered(client: TestClient) -> None:
    first = monte_carlo(client, seed=7)
    second = monte_carlo(client, seed=7)
    assert first == second
    assert first["runs"] == 300
    assert first["p10_final"] <= first["median_final"] <= first["p90_final"]
    assert 0.0 <= first["confidence_index_pct"] <= 100.0
    assert 0.0 <= first["recession_resilience_score"] <= 100.0
    assert first["distribution"]
    for point in first["distribution"]:
        assert point["p10"] <= point["p50"] <= point["p90"]


def test_monte_carlo_distribution_spans_the_retirement_horizon(
    client: TestClient,
) -> None:
    body = monte_carlo(client, current_age=40, target_retirement_age=45)
    assert body["target_retirement_age"] == 45
    assert [point["year"] for point in body["distribution"]] == [1, 2, 3, 4, 5]


def test_monte_carlo_more_savings_raise_the_median(client: TestClient) -> None:
    low = monte_carlo(client, monthly_savings=500, seed=1)
    high = monte_carlo(client, monthly_savings=3000, seed=1)
    assert high["median_final"] > low["median_final"]


def test_monte_carlo_reports_the_swr(client: TestClient) -> None:
    body = monte_carlo(client, seed=3)
    assert body["safe_withdrawal_rate_pct"] >= 0.0
    assert 0.0 <= body["swr_confidence_pct"] <= 100.0


def test_monte_carlo_validates_its_inputs(client: TestClient) -> None:
    assert client.post(MC, json={"runs": 50}).status_code == 422
    assert client.post(MC, json={"annual_vol_pct": 0}).status_code == 422


# --------------------------------------------------------------------------- #
# scenarios & life events (§4.5.4)
# --------------------------------------------------------------------------- #
def test_scenario_crud_lifecycle(client: TestClient) -> None:
    created = client.post(
        SCEN,
        json={
            "name": "Aggressive",
            "monthly_savings": 2500,
            "annual_return_pct": 9.0,
            "horizon_years": 25,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["name"] == "Aggressive"
    assert body["monthly_savings"] == 2500.0
    assert body["annual_return_pct"] == 9.0
    assert body["horizon_years"] == 25
    assert body["life_events"] == []
    scenario_id = body["id"]

    assert [s["id"] for s in client.get(SCEN).json()] == [scenario_id]
    assert client.get(f"{SCEN}/{scenario_id}").json()["id"] == scenario_id

    updated = client.put(f"{SCEN}/{scenario_id}", json={"monthly_savings": 3000})
    assert updated.status_code == 200
    assert updated.json()["monthly_savings"] == 3000.0
    assert updated.json()["name"] == "Aggressive"  # an omitted field is untouched

    assert client.delete(f"{SCEN}/{scenario_id}").status_code == 204
    assert client.get(f"{SCEN}/{scenario_id}").status_code == 404


def test_missing_scenario_is_not_found(client: TestClient) -> None:
    r = client.get(f"{SCEN}/999")
    assert r.status_code == 404
    assert r.json()["code"] == "SCENARIO_NOT_FOUND"


def test_scenario_horizon_must_be_within_bounds(client: TestClient) -> None:
    assert client.post(SCEN, json={"name": "X", "horizon_years": 0}).status_code == 422
    assert client.post(SCEN, json={"name": "X", "horizon_years": 61}).status_code == 422


def test_life_event_crud_and_embedding(client: TestClient) -> None:
    scenario_id = client.post(SCEN, json={"name": "Base"}).json()["id"]
    created = client.post(
        LIFE,
        json={
            "scenario_id": scenario_id,
            "name": "Wedding",
            "amount": -20000,
            "event_date": "2030-06-01",
        },
    )
    assert created.status_code == 201, created.text
    event = created.json()
    assert event["amount"] == -20000.0
    event_id = event["id"]

    listed = client.get(LIFE, params={"scenario_id": scenario_id}).json()
    assert [e["id"] for e in listed] == [event_id]
    embedded = client.get(f"{SCEN}/{scenario_id}").json()["life_events"]
    assert [e["id"] for e in embedded] == [event_id]

    assert client.delete(f"{LIFE}/{event_id}").status_code == 204
    assert client.delete(f"{LIFE}/{event_id}").status_code == 404


def test_life_event_requires_a_real_scenario(client: TestClient) -> None:
    r = client.post(
        LIFE,
        json={
            "scenario_id": 424242,
            "name": "Ghost",
            "amount": 100,
            "event_date": "2030-01-01",
        },
    )
    assert r.status_code == 404
    assert r.json()["code"] == "SCENARIO_NOT_FOUND"


def test_deleting_a_scenario_removes_its_life_events(client: TestClient) -> None:
    scenario_id = client.post(SCEN, json={"name": "Doomed"}).json()["id"]
    client.post(
        LIFE,
        json={
            "scenario_id": scenario_id,
            "name": "Trip",
            "amount": -5000,
            "event_date": "2031-01-01",
        },
    )
    assert client.delete(f"{SCEN}/{scenario_id}").status_code == 204
    assert client.get(LIFE, params={"scenario_id": scenario_id}).json() == []
