import calendar
import datetime as dt
from typing import Any

from app.models import Goal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

PREVIEW_URL = "/api/goals/preview"
URL = "/api/goals"

TODAY = dt.date.today()


def months_ahead(n: int) -> dt.date:
    """A date exactly `n` months from today (mirrors the service's month math)."""
    year, month_index = divmod(TODAY.year * 12 + (TODAY.month - 1) + n, 12)
    month = month_index + 1
    day = min(TODAY.day, calendar.monthrange(year, month)[1])
    return dt.date(year, month, day)


def payload(**over: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "name": "Emergency Fund",
        "icon": "savings",
        "horizon_type": "short",
        "target": 12_000,
        "current": 0,
        "monthly_allocation": 500,
        "target_date": months_ahead(12).isoformat(),
    }
    body.update(over)
    return body


def create(client: TestClient, **over: Any) -> dict[str, Any]:
    r = client.post(URL, json=payload(**over))
    assert r.status_code == 201, r.text
    return r.json()


# --------------------------------------------------------------------------- #
# Preview (Dashboard)
# --------------------------------------------------------------------------- #
def test_preview_empty(client: TestClient) -> None:
    body = client.get(PREVIEW_URL).json()
    assert body == {"items": [], "total_count": 0, "funded_pct": 0.0}


def test_preview_lists_active_goals_sorted(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add(
            Goal(
                name="Vacation",
                icon="flight",
                horizon_type="short",
                target_cents=500_000,
                current_cents=500_000,
                monthly_allocation_cents=0,
            )
        )
        db.add(
            Goal(
                name="Emergency Fund",
                icon="savings",
                horizon_type="short",
                target_cents=1_000_000,
                current_cents=250_000,
                monthly_allocation_cents=50_000,
                target_date=dt.date(2027, 1, 1),
            )
        )
        db.add(Goal(name="Old Goal", horizon_type="long", is_archived=True))
        db.commit()

    body = client.get(PREVIEW_URL).json()
    assert body["total_count"] == 2
    # Dated goals first (by date), undated goals after (by id); archived excluded.
    assert [g["name"] for g in body["items"]] == ["Emergency Fund", "Vacation"]

    fund = body["items"][0]
    assert fund["icon"] == "savings"
    assert fund["horizon_type"] == "short"
    assert fund["current"] == 2500.0
    assert fund["target"] == 10000.0
    assert fund["pct"] == 25.0
    assert fund["monthly_allocation"] == 500.0
    assert fund["target_date"] == "2027-01-01"
    assert body["items"][1]["pct"] == 100.0
    assert body["items"][1]["target_date"] is None
    # (250000 + 500000) / (1000000 + 500000) = 50%
    assert body["funded_pct"] == 50.0


def test_preview_zero_target_has_zero_pct(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add(Goal(name="No Target", horizon_type="long", target_cents=0))
        db.commit()

    body = client.get(PREVIEW_URL).json()
    assert body["items"][0]["pct"] == 0.0
    assert body["funded_pct"] == 0.0


# --------------------------------------------------------------------------- #
# CRUD
# --------------------------------------------------------------------------- #
def test_create_and_list(client: TestClient) -> None:
    data = create(client)
    assert data["name"] == "Emergency Fund"
    assert data["target"] == 12_000.0
    assert data["current"] == 0.0
    assert data["monthly_allocation"] == 500.0
    assert data["is_archived"] is False
    assert data["icon"] == "savings"

    listed = client.get(URL).json()
    assert listed["total_count"] == 1
    assert [g["name"] for g in listed["goals"]] == ["Emergency Fund"]


def test_amounts_stored_as_cents(client: TestClient) -> None:
    data = create(client, target="19.99")
    assert data["target"] == 19.99


def test_bad_horizon_rejected(client: TestClient) -> None:
    r = client.post(URL, json=payload(horizon_type="medium"))
    assert r.status_code == 422
    assert r.json()["code"] == "VALIDATION_ERROR"


def test_get_and_404(client: TestClient) -> None:
    data = create(client)
    assert client.get(f"{URL}/{data['id']}").json()["id"] == data["id"]
    r = client.get(f"{URL}/9999")
    assert r.status_code == 404
    assert r.json()["code"] == "GOAL_NOT_FOUND"


def test_update_partial_and_404(client: TestClient) -> None:
    data = create(client)
    r = client.put(f"{URL}/{data['id']}", json={"name": "Rainy Day", "target": 20_000})
    assert r.status_code == 200
    assert r.json()["name"] == "Rainy Day"
    assert r.json()["target"] == 20_000.0
    assert r.json()["monthly_allocation"] == 500.0  # untouched
    assert client.put(f"{URL}/9999", json={"name": "x"}).status_code == 404


def test_delete_and_404(client: TestClient) -> None:
    data = create(client)
    assert client.delete(f"{URL}/{data['id']}").status_code == 204
    assert client.get(f"{URL}/{data['id']}").status_code == 404


def test_unknown_account_rejected(client: TestClient) -> None:
    r = client.post(URL, json=payload(account_id=9999))
    assert r.status_code == 422
    assert r.json()["code"] == "ACCOUNT_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Pacing math (§4.4)
# --------------------------------------------------------------------------- #
def test_kpi_summary_and_pacing(client: TestClient) -> None:
    behind = create(
        client,
        name="Behind",
        target=12_000,
        current=0,
        monthly_allocation=500,
        target_date=months_ahead(12).isoformat(),
    )  # required 1000, delta -500
    create(
        client,
        name="On Track",
        target=6_000,
        current=3_000,
        monthly_allocation=1_000,
        target_date=months_ahead(6).isoformat(),
    )  # required 500, delta +500

    assert behind["months_remaining"] == 12
    assert behind["required_monthly"] == 1_000.0
    assert behind["pacing_delta"] == -500.0
    assert behind["on_track"] is False
    assert behind["projected_completion_date"] == months_ahead(24).isoformat()

    body = client.get(URL).json()
    assert body["total_target_capital"] == 18_000.0
    assert body["currently_funded"] == 3_000.0
    assert body["funded_pct"] == 16.67
    assert body["monthly_allocation_total"] == 1_500.0
    assert body["on_track_count"] == 1
    assert body["total_count"] == 2
    # "On Track" completes sooner (3 months) than "Behind" (24 months).
    assert body["next_milestone"]["name"] == "On Track"
    assert body["next_milestone"]["remaining"] == 3_000.0


def test_goal_without_deadline_is_on_track(client: TestClient) -> None:
    data = create(
        client, target_date=None, target=5_000, current=0, monthly_allocation=100
    )
    assert data["months_remaining"] is None
    assert data["required_monthly"] == 0.0
    assert data["on_track"] is True
    assert data["projected_completion_date"] == months_ahead(50).isoformat()


def test_next_milestone_null_when_all_funded(client: TestClient) -> None:
    create(client, target=1_000, current=1_000, monthly_allocation=0)
    assert client.get(URL).json()["next_milestone"] is None


# --------------------------------------------------------------------------- #
# Contributions
# --------------------------------------------------------------------------- #
def test_add_contribution_raises_current_and_histories(client: TestClient) -> None:
    data = create(
        client, target=1_000, current=200, monthly_allocation=0, target_date=None
    )
    r = client.post(
        f"{URL}/{data['id']}/contributions",
        json={"amount": 250, "contribution_date": TODAY.isoformat(), "note": "Bonus"},
    )
    assert r.status_code == 201, r.text
    contrib = r.json()
    assert contrib["amount"] == 250.0
    assert contrib["source"] == "manual"
    assert contrib["note"] == "Bonus"

    assert client.get(f"{URL}/{data['id']}").json()["current"] == 450.0

    history = client.get(f"{URL}/{data['id']}/contributions").json()
    assert len(history) == 1
    assert history[0]["amount"] == 250.0


def test_contribution_requires_positive_amount(client: TestClient) -> None:
    data = create(client)
    r = client.post(
        f"{URL}/{data['id']}/contributions",
        json={"amount": 0, "contribution_date": TODAY.isoformat()},
    )
    assert r.status_code == 422


def test_contribution_history_404_for_missing_goal(client: TestClient) -> None:
    assert client.get(f"{URL}/9999/contributions").status_code == 404


# --------------------------------------------------------------------------- #
# Allocations
# --------------------------------------------------------------------------- #
def test_set_allocations_persists_and_reports_cushion(client: TestClient) -> None:
    client.patch("/api/workspace", json={"monthly_surplus": 2_000})
    a = create(client, name="A", monthly_allocation=0)
    b = create(client, name="B", monthly_allocation=0)

    r = client.put(
        f"{URL}/allocations",
        json={
            "allocations": [
                {"goal_id": a["id"], "monthly_allocation_cents": 100_000},
                {"goal_id": b["id"], "monthly_allocation_cents": 50_000},
            ]
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["monthly_surplus"] == 2_000.0
    assert body["allocated_total"] == 1_500.0
    assert body["unallocated_cushion"] == 500.0
    assert len(body["timeline"]) == 2

    goals = client.get(URL).json()["goals"]
    listed = {g["name"]: g["monthly_allocation"] for g in goals}
    assert listed == {"A": 1_000.0, "B": 500.0}


def test_set_allocations_over_surplus_rejected(client: TestClient) -> None:
    client.patch("/api/workspace", json={"monthly_surplus": 1_000})
    a = create(client, name="A", monthly_allocation=0)
    allocation = {"goal_id": a["id"], "monthly_allocation_cents": 250_000}
    r = client.put(f"{URL}/allocations", json={"allocations": [allocation]})
    assert r.status_code == 422
    assert r.json()["code"] == "OVER_ALLOCATED"


def test_set_allocations_unknown_goal_404(client: TestClient) -> None:
    r = client.put(
        f"{URL}/allocations",
        json={"allocations": [{"goal_id": 9999, "monthly_allocation_cents": 100}]},
    )
    assert r.status_code == 404
    assert r.json()["code"] == "GOAL_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Auto-Rebalance Solver
# --------------------------------------------------------------------------- #
def test_rebalance_moves_cushion_to_behind_goal(client: TestClient) -> None:
    create(
        client,
        name="Donor",
        target=6_000,
        current=0,
        monthly_allocation=1_000,
        target_date=months_ahead(12).isoformat(),
    )  # required 500, cushion 500
    create(
        client,
        name="Behind",
        target=12_000,
        current=0,
        monthly_allocation=500,
        target_date=months_ahead(12).isoformat(),
    )  # required 1000, shortfall 500

    r = client.post(f"{URL}/rebalance")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["feasible"] is True
    assert len(body["changes"]) == 2

    goals = client.get(URL).json()["goals"]
    listed = {g["name"]: g["monthly_allocation"] for g in goals}
    assert listed == {"Donor": 500.0, "Behind": 1_000.0}


def test_rebalance_partial_when_cushion_insufficient(client: TestClient) -> None:
    create(
        client,
        name="Donor",
        target=6_000,
        current=0,
        monthly_allocation=100,
        target_date=months_ahead(12).isoformat(),
    )  # required 500 → already behind, not a donor
    create(
        client,
        name="Behind",
        target=12_000,
        current=0,
        monthly_allocation=0,
        target_date=months_ahead(12).isoformat(),
    )  # shortfall 1000, no donors
    r = client.post(f"{URL}/rebalance").json()
    assert r["feasible"] is False
    assert r["changes"] == []


def test_rebalance_noop_when_all_on_track(client: TestClient) -> None:
    create(
        client,
        name="Funded",
        target=1_000,
        current=1_000,
        monthly_allocation=0,
        target_date=months_ahead(6).isoformat(),
    )
    r = client.post(f"{URL}/rebalance").json()
    assert r["feasible"] is True
    assert r["changes"] == []
