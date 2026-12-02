import datetime as dt
from typing import Any

import httpx2
from app.models import WorkspaceSettings
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from tests.conftest import CategoryIds

TXN_URL = "/api/transactions"
MONTHLY = "/api/summary/monthly"
TRENDS = "/api/summary/trends"
CASHFLOW = "/api/summary/cashflow"
PERIOD = "/api/summary/period"
HEATMAP = "/api/summary/activity-heatmap"


def add(
    client: TestClient,
    cat: CategoryIds,
    *,
    date: str,
    amount: float,
    type: str = "expense",
    category: str = "Groceries",
) -> httpx2.Response:
    r = client.post(
        TXN_URL,
        json={
            "amount": amount,
            "type": type,
            "date": date,
            "description": "test",
            "category_id": cat[type, category],
        },
    )
    assert r.status_code == 201, r.text
    return r


def first_of_month(offset: int) -> dt.date:
    """First day of the month `offset` months before the current one."""
    today = dt.date.today()
    index = today.year * 12 + (today.month - 1) - offset
    return dt.date(index // 12, index % 12 + 1, 1)


# ---------- monthly ----------
def test_monthly_summary_totals_and_breakdown(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date="2026-10-05", amount=5000, type="income", category="Salary")
    add(client, cat, date="2026-10-06", amount=30, category="Groceries")
    add(client, cat, date="2026-10-20", amount=10, category="Groceries")
    add(client, cat, date="2026-10-21", amount=60, category="Housing")

    body: dict[str, Any] = client.get(MONTHLY, params={"month": "2026-10"}).json()
    assert body["month"] == "2026-10"
    assert (body["income"], body["expense"], body["net"]) == (5000, 100, 4900)

    by_name = {c["name"]: c for c in body["by_category"]}
    assert by_name["Groceries"]["total"] == 40
    assert by_name["Groceries"]["pct"] == 40.0
    assert by_name["Housing"]["pct"] == 60.0
    assert by_name["Salary"]["pct"] == 100.0
    # Expense pcts sum to 100 on their own, independent of income.
    expense_pct = sum(c["pct"] for c in body["by_category"] if c["type"] == "expense")
    assert expense_pct == 100.0


def test_monthly_summary_respects_month_boundaries(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date="2026-09-30", amount=1)
    add(client, cat, date="2026-10-01", amount=2)
    add(client, cat, date="2026-10-31", amount=4)
    add(client, cat, date="2026-11-01", amount=8)

    body = client.get(MONTHLY, params={"month": "2026-10"}).json()
    assert body["expense"] == 6


def test_monthly_summary_december(client: TestClient, cat: CategoryIds) -> None:
    add(client, cat, date="2026-12-31", amount=7)
    add(client, cat, date="2027-01-01", amount=9)
    assert client.get(MONTHLY, params={"month": "2026-12"}).json()["expense"] == 7


def test_monthly_summary_empty_month(client: TestClient) -> None:
    body = client.get(MONTHLY, params={"month": "2020-01"}).json()
    assert body == {
        "month": "2020-01",
        "income": 0,
        "expense": 0,
        "net": 0,
        "by_category": [],
    }


def test_monthly_summary_defaults_to_current_month(client: TestClient) -> None:
    body = client.get(MONTHLY).json()
    assert body["month"] == dt.date.today().strftime("%Y-%m")


def test_monthly_summary_rejects_bad_month(client: TestClient) -> None:
    for bad in ("2026-13", "2026-1", "26-10", "abc", "2026-10-01", "0000-01"):
        r = client.get(MONTHLY, params={"month": bad})
        assert r.status_code == 422, bad
        assert r.json()["code"] == "VALIDATION_ERROR"


# ---------- trends ----------
def test_trends_defaults_to_twelve_months_oldest_first(client: TestClient) -> None:
    points = client.get(TRENDS).json()
    assert len(points) == 12
    months = [p["month"] for p in points]
    assert months == sorted(months)
    assert months[-1] == dt.date.today().strftime("%Y-%m")
    assert all(p["income"] == p["expense"] == p["net"] == 0 for p in points)


def test_trends_aggregate_and_zero_fill(client: TestClient, cat: CategoryIds) -> None:
    this_month = first_of_month(0).isoformat()
    two_ago = first_of_month(2).isoformat()
    add(client, cat, date=two_ago, amount=40)
    add(client, cat, date=this_month, amount=100, type="income", category="Salary")
    add(client, cat, date=this_month, amount=25)

    points = client.get(TRENDS, params={"months": 3}).json()
    assert [p["month"] for p in points] == [
        two_ago[:7],
        first_of_month(1).isoformat()[:7],
        this_month[:7],
    ]
    assert [(p["income"], p["expense"], p["net"]) for p in points] == [
        (0, 40, -40),
        (0, 0, 0),
        (100, 25, 75),
    ]


def test_trends_exclude_transactions_outside_window(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date=first_of_month(5).isoformat(), amount=999)
    points = client.get(TRENDS, params={"months": 3}).json()
    assert sum(p["expense"] for p in points) == 0


def test_trends_rejects_bad_months(client: TestClient) -> None:
    assert client.get(TRENDS, params={"months": 0}).status_code == 422
    assert client.get(TRENDS, params={"months": 61}).status_code == 422


# ---------- cashflow ----------
def test_cashflow_daily_buckets(client: TestClient, cat: CategoryIds) -> None:
    add(client, cat, date="2026-10-05", amount=100, type="income", category="Salary")
    add(client, cat, date="2026-10-06", amount=30, category="Groceries")

    body = client.get(
        CASHFLOW, params={"from": "2026-10-01", "to": "2026-10-07", "bucket": "day"}
    ).json()
    assert body["bucket"] == "day"
    assert len(body["points"]) == 7  # zero-filled per day
    assert body["total_in"] == 100
    assert body["total_out"] == 30
    assert body["total_net"] == 70
    by_date = {p["date"]: p for p in body["points"]}
    assert by_date["2026-10-05"]["money_in"] == 100
    assert by_date["2026-10-06"]["money_out"] == 30
    assert body["points"][-1]["cumulative_net"] == 70


def test_cashflow_weekly_buckets(client: TestClient, cat: CategoryIds) -> None:
    # 2026-01-05 is a Monday; the 7th shares its week, the 12th starts the next.
    add(client, cat, date="2026-01-05", amount=10)
    add(client, cat, date="2026-01-07", amount=20)
    add(client, cat, date="2026-01-12", amount=40)

    body = client.get(
        CASHFLOW, params={"from": "2026-01-05", "to": "2026-01-18", "bucket": "week"}
    ).json()
    by_date = {p["date"]: p for p in body["points"]}
    assert by_date["2026-01-05"]["money_out"] == 30
    assert by_date["2026-01-12"]["money_out"] == 40


def test_cashflow_default_range_is_30_days(client: TestClient) -> None:
    body = client.get(CASHFLOW).json()
    assert body["bucket"] == "day"
    assert len(body["points"]) == 30
    assert body["date_to"] == dt.date.today().isoformat()


# ---------- period ----------
def test_period_summary_totals_and_savings_rate(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date="2026-10-05", amount=5000, type="income", category="Salary")
    add(client, cat, date="2026-10-06", amount=30, category="Groceries")
    add(client, cat, date="2026-10-20", amount=10, category="Groceries")
    add(client, cat, date="2026-10-21", amount=60, category="Housing")

    body: dict[str, Any] = client.get(
        PERIOD, params={"from": "2026-10-01", "to": "2026-10-31"}
    ).json()
    assert body["date_from"] == "2026-10-01"
    assert body["date_to"] == "2026-10-31"
    assert body["money_in"] == 5000
    assert body["money_out"] == 100
    assert body["left_over"] == 4900
    assert body["savings_rate_pct"] == 98.0
    assert body["threshold"] == 0.0

    slices = {s["name"]: s for s in body["by_category"]}
    assert [s["name"] for s in body["by_category"]] == ["Housing", "Groceries"]
    assert slices["Housing"]["total"] == 60
    assert slices["Housing"]["pct"] == 60.0
    assert slices["Groceries"]["pct"] == 40.0
    assert slices["Groceries"]["category_id"] == cat["expense", "Groceries"]


def test_period_summary_previous_period_deltas(
    client: TestClient, cat: CategoryIds
) -> None:
    # For Oct 1-31 (31 days) the prior window is Aug 31 - Sep 30.
    add(client, cat, date="2026-09-10", amount=4000, type="income", category="Salary")
    add(client, cat, date="2026-09-15", amount=80, category="Groceries")
    add(client, cat, date="2026-10-05", amount=5000, type="income", category="Salary")
    add(client, cat, date="2026-10-06", amount=100, category="Groceries")

    body = client.get(PERIOD, params={"from": "2026-10-01", "to": "2026-10-31"}).json()
    deltas = body["prev_period_deltas"]
    assert deltas["money_in"] == {"diff": 1000.0, "pct": 25.0}
    assert deltas["money_out"] == {"diff": 20.0, "pct": 25.0}
    assert deltas["left_over"] == {"diff": 980.0, "pct": 25.0}


def test_period_summary_no_income_has_null_savings_rate(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date="2026-10-06", amount=30, category="Groceries")
    body = client.get(PERIOD, params={"from": "2026-10-01", "to": "2026-10-31"}).json()
    assert body["money_in"] == 0
    assert body["savings_rate_pct"] is None
    assert body["prev_period_deltas"]["money_in"]["pct"] is None


def test_period_summary_rolls_up_the_tail_into_other(
    client: TestClient, cat: CategoryIds
) -> None:
    for index, name in enumerate(
        ["Housing", "Utilities", "Groceries", "Dining/Coffee", "Transportation"]
    ):
        add(client, cat, date="2026-10-06", amount=100 - index, category=name)
    add(client, cat, date="2026-10-07", amount=95, category="Healthcare")

    slices = client.get(
        PERIOD, params={"from": "2026-10-01", "to": "2026-10-31"}
    ).json()["by_category"]
    assert len(slices) == 6
    assert slices[-1]["category_id"] is None
    assert slices[-1]["name"] == ""
    assert slices[-1]["total"] == 95  # 6th ranked category rolled into Other


def test_period_summary_threshold_from_workspace(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add(WorkspaceSettings(monthly_threshold_cents=150000))
        db.commit()

    body = client.get(PERIOD, params={"from": "2026-10-01", "to": "2026-10-31"}).json()
    assert body["threshold"] == 1500.0


# ---------- activity heatmap ----------
def test_activity_heatmap_zero_filled_days_and_counts(
    client: TestClient, cat: CategoryIds
) -> None:
    add(client, cat, date="2026-10-02", amount=100, type="income", category="Salary")
    add(client, cat, date="2026-10-02", amount=30, category="Groceries")
    add(client, cat, date="2026-10-03", amount=10, category="Groceries")

    body = client.get(HEATMAP, params={"from": "2026-10-01", "to": "2026-10-04"}).json()
    assert body["date_from"] == "2026-10-01"
    assert body["date_to"] == "2026-10-04"
    assert [d["date"] for d in body["days"]] == [
        "2026-10-01",
        "2026-10-02",
        "2026-10-03",
        "2026-10-04",
    ]
    by_date = {d["date"]: d for d in body["days"]}
    assert by_date["2026-10-01"] == {
        "date": "2026-10-01",
        "inflow": 0,
        "outflow": 0,
        "event_count": 0,
        "intensity": 0,
    }
    assert by_date["2026-10-02"]["inflow"] == 100
    assert by_date["2026-10-02"]["outflow"] == 30
    assert by_date["2026-10-02"]["event_count"] == 2
    assert by_date["2026-10-03"]["outflow"] == 10
    assert by_date["2026-10-03"]["event_count"] == 1
    assert body["max_outflow"] == 30


def test_activity_heatmap_computes_intensity_quartiles(
    client: TestClient, cat: CategoryIds
) -> None:
    # Four active days with outflows 10/20/30/40 -> quartiles 17.5/25/32.5.
    for index, amount in enumerate([10, 20, 30, 40]):
        add(client, cat, date=f"2026-10-0{index + 1}", amount=amount)

    days = client.get(
        HEATMAP, params={"from": "2026-10-01", "to": "2026-10-04"}
    ).json()["days"]
    assert [d["intensity"] for d in days] == [1, 2, 3, 4]


def test_activity_heatmap_defaults_to_90_days(client: TestClient) -> None:
    body = client.get(HEATMAP).json()
    assert len(body["days"]) == 90
    assert body["date_to"] == dt.date.today().isoformat()
