import datetime as dt

from app.models import Goal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

URL = "/api/goals/preview"


def test_preview_empty(client: TestClient) -> None:
    body = client.get(URL).json()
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

    body = client.get(URL).json()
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

    body = client.get(URL).json()
    assert body["items"][0]["pct"] == 0.0
    assert body["funded_pct"] == 0.0
