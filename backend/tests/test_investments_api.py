import datetime as dt

from app.models import Holding, PriceSnapshot
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

URL = "/api/investments/preview"


def test_preview_empty(client: TestClient) -> None:
    body = client.get(URL).json()
    assert body == {"total_portfolio_value": 0.0, "movers": [], "watchlist": []}


def test_preview_movers_watchlist_and_portfolio_value(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add(
            Holding(
                ticker="AAPL",
                name="Apple Inc.",
                asset_type="stock",
                asset_class="us_equities",
                shares=10,
                current_price_cents=20000,
                prev_close_cents=19000,
            )
        )
        db.add(
            Holding(
                ticker="VOO",
                name="Vanguard S&P 500",
                asset_type="etf",
                asset_class="us_equities",
                shares=2,
                current_price_cents=40000,
                prev_close_cents=39000,
            )
        )
        db.add(
            Holding(
                ticker="BND",
                name="Total Bond Market",
                asset_type="bond",
                asset_class="fixed_income",
                is_watchlist=True,
                current_price_cents=7500,
                prev_close_cents=7500,
            )
        )
        db.add(
            PriceSnapshot(
                symbol="AAPL", snapshot_date=dt.date(2026, 11, 1), close_cents=18000
            )
        )
        db.add(
            PriceSnapshot(
                symbol="AAPL", snapshot_date=dt.date(2026, 11, 2), close_cents=19000
            )
        )
        db.add(
            PriceSnapshot(
                symbol="AAPL", snapshot_date=dt.date(2026, 11, 3), close_cents=19500
            )
        )
        db.commit()

    body = client.get(URL).json()
    # Watchlist holdings are excluded from the portfolio total.
    assert body["total_portfolio_value"] == 2800.0
    # Movers are ordered by absolute day change.
    assert [m["ticker"] for m in body["movers"]] == ["AAPL", "VOO"]

    aapl = body["movers"][0]
    assert aapl["name"] == "Apple Inc."
    assert aapl["asset_type"] == "stock"
    assert aapl["price"] == 200.0
    assert aapl["change_pct"] == 5.26
    assert aapl["sparkline"] == [180.0, 190.0, 195.0]

    assert body["movers"][1]["change_pct"] == 2.56
    assert [w["ticker"] for w in body["watchlist"]] == ["BND"]
    assert body["watchlist"][0]["change_pct"] == 0.0


def test_preview_null_change_pct_without_previous_close(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add(
            Holding(
                ticker="NEW",
                name="New Listing",
                asset_type="stock",
                asset_class="us_equities",
                shares=1,
                current_price_cents=5000,
                prev_close_cents=0,
            )
        )
        db.commit()

    body = client.get(URL).json()
    assert body["movers"][0]["change_pct"] is None
    assert body["movers"][0]["sparkline"] == []
