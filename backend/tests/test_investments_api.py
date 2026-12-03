import datetime as dt

import httpx
from app.models import AssetAllocationTarget, Holding, PriceSnapshot
from app.services import market_data_service
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

URL = "/api/investments/preview"
SUMMARY = "/api/investments/summary"
ALLOCATION = "/api/investments/allocation"
HOLDINGS = "/api/investments/holdings"
ACTIVITY = "/api/investments/activity"
MOVERS = "/api/investments/movers"
SYNC = "/api/investments/sync"
EXPORT = "/api/investments/export"


def _seed_portfolio(db: Session) -> None:
    """A three-position book plus a two-point S&P 500 history."""
    db.add_all(
        [
            Holding(
                ticker="VTI",
                name="Vanguard Total Market",
                asset_type="etf",
                asset_class="us_equities",
                shares=10,
                avg_cost_cents=20_000,
                current_price_cents=25_000,
            ),
            Holding(
                ticker="BND",
                name="Vanguard Total Bond",
                asset_type="bond",
                asset_class="fixed_income",
                shares=20,
                avg_cost_cents=7_500,
                current_price_cents=7_500,
            ),
            Holding(
                ticker="CASH",
                name="Brokerage Cash",
                asset_type="cash",
                asset_class="cash",
                shares=1,
                avg_cost_cents=1_000_000,
                current_price_cents=1_000_000,
            ),
            Holding(
                ticker="WATCH",
                name="Watchlist Only",
                asset_type="stock",
                asset_class="us_equities",
                is_watchlist=True,
                shares=0,
                current_price_cents=12_000,
                prev_close_cents=11_000,
            ),
        ]
    )
    for symbol, closes in {
        "VTI": [(dt.date(2026, 1, 1), 20_000), (dt.date(2026, 2, 1), 25_000)],
        "BND": [(dt.date(2026, 1, 1), 7_500), (dt.date(2026, 2, 1), 7_500)],
        "CASH": [(dt.date(2026, 1, 1), 1_000_000), (dt.date(2026, 2, 1), 1_000_000)],
        market_data_service.BENCHMARK_SYMBOL: [
            (dt.date(2026, 1, 1), 400_000),
            (dt.date(2026, 2, 1), 440_000),
        ],
    }.items():
        for day, close in closes:
            db.add(PriceSnapshot(symbol=symbol, snapshot_date=day, close_cents=close))
    db.commit()


# --------------------------------------------------------------------------- #
# Preview (Dashboard mini-card)
# --------------------------------------------------------------------------- #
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


# --------------------------------------------------------------------------- #
# Summary
# --------------------------------------------------------------------------- #
def test_summary_totals_and_benchmark_curve(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        _seed_portfolio(db)

    body = client.get(SUMMARY, params={"timeframe": "YTD"}).json()
    assert body["total_portfolio_value"] == 14000.0
    assert body["total_invested"] == 13500.0
    assert body["cash_balance"] == 10000.0
    assert body["unrealized_gains"] == 500.0
    assert body["unrealized_gains_pct"] == 3.7
    assert body["period_return"] == 500.0
    assert body["period_return_pct"] == 3.7
    # S&P 500 normalized to the portfolio's starting value (+10%).
    assert body["benchmark_return_pct"] == 10.0
    assert body["source"] == "cache"
    assert body["updated_at"] is not None

    series = body["series"]
    assert [p["date"] for p in series] == ["2026-01-01", "2026-02-01"]
    assert series[0]["portfolio"] == 13500.0
    assert series[0]["benchmark"] == 13500.0
    assert series[1]["portfolio"] == 14000.0
    assert series[1]["benchmark"] == 14850.0


def test_summary_timeframe_clips_the_series(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        _seed_portfolio(db)
        # A much older point that "1M" must leave out.
        db.add(
            PriceSnapshot(
                symbol="VTI", snapshot_date=dt.date(2025, 1, 1), close_cents=1
            )
        )
        db.commit()

    body = client.get(SUMMARY, params={"timeframe": "1M"}).json()
    assert [p["date"] for p in body["series"]] == ["2026-02-01"]
    assert body["period_return"] == 0.0


def test_summary_empty_portfolio(client: TestClient) -> None:
    body = client.get(SUMMARY, params={"timeframe": "ALL"}).json()
    assert body["total_portfolio_value"] == 0.0
    assert body["series"] == []
    assert body["period_return_pct"] is None


def test_summary_rejects_unknown_timeframe(client: TestClient) -> None:
    response = client.get(SUMMARY, params={"timeframe": "5Y"})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


# --------------------------------------------------------------------------- #
# Allocation
# --------------------------------------------------------------------------- #
def test_allocation_slices_and_targets(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        _seed_portfolio(db)

    body = client.get(ALLOCATION).json()
    assert body["total_value"] == 14000.0
    by_class = {s["asset_class"]: s for s in body["slices"]}
    assert [s["asset_class"] for s in body["slices"]] == [
        "us_equities",
        "intl_equities",
        "fixed_income",
        "cash",
    ]
    assert by_class["us_equities"]["value"] == 2500.0
    assert by_class["us_equities"]["pct"] == 17.86
    assert by_class["fixed_income"]["pct"] == 10.71
    assert by_class["cash"]["pct"] == 71.43
    assert by_class["intl_equities"]["pct"] == 0.0
    assert all(s["target_pct"] == 0.0 for s in body["slices"])

    updated = client.put(
        "/api/investments/allocation/targets",
        json={
            "targets": [
                {"asset_class": "us_equities", "target_pct": 60},
                {"asset_class": "intl_equities", "target_pct": 20},
                {"asset_class": "fixed_income", "target_pct": 15},
                {"asset_class": "cash", "target_pct": 5},
            ]
        },
    ).json()
    targets = {s["asset_class"]: s["target_pct"] for s in updated["slices"]}
    assert targets == {
        "us_equities": 60.0,
        "intl_equities": 20.0,
        "fixed_income": 15.0,
        "cash": 5.0,
    }

    with session_factory() as db:
        assert len(db.query(AssetAllocationTarget).all()) == 4


def test_allocation_targets_may_not_exceed_100(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    response = client.put(
        "/api/investments/allocation/targets",
        json={
            "targets": [
                {"asset_class": "us_equities", "target_pct": 70},
                {"asset_class": "cash", "target_pct": 40},
            ]
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "TARGETS_EXCEED_100"


def test_allocation_targets_upsert_in_place(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    client.put(
        "/api/investments/allocation/targets",
        json={"targets": [{"asset_class": "cash", "target_pct": 10}]},
    )
    client.put(
        "/api/investments/allocation/targets",
        json={"targets": [{"asset_class": "cash", "target_pct": 25}]},
    )
    with session_factory() as db:
        rows = db.query(AssetAllocationTarget).all()
        assert len(rows) == 1
        assert rows[0].target_pct == 25


# --------------------------------------------------------------------------- #
# Holdings CRUD
# --------------------------------------------------------------------------- #
def test_holdings_crud_and_filter(client: TestClient) -> None:
    created = client.post(
        HOLDINGS,
        json={
            "ticker": "aapl",
            "name": "Apple Inc.",
            "asset_type": "stock",
            "asset_class": "us_equities",
            "shares": 10,
            "avg_cost": 150.0,
            "current_price": 200.0,
        },
    )
    assert created.status_code == 201
    body = created.json()
    # The ticker is normalised and the return is derived from the cost basis.
    assert body["ticker"] == "AAPL"
    assert body["total_value"] == 2000.0
    assert body["cost_basis"] == 1500.0
    assert body["return_amount"] == 500.0
    assert body["return_pct"] == 33.33
    holding_id = body["id"]

    client.post(
        HOLDINGS,
        json={
            "ticker": "BND",
            "name": "Total Bond",
            "asset_type": "bond",
            "asset_class": "fixed_income",
            "shares": 5,
            "avg_cost": 75.0,
            "current_price": 75.0,
        },
    )

    listing = client.get(HOLDINGS).json()
    assert listing["total_count"] == 2
    assert listing["total_value"] == 2375.0

    only_bonds = client.get(HOLDINGS, params={"asset_type": "bond"}).json()
    assert [h["ticker"] for h in only_bonds["items"]] == ["BND"]

    updated = client.put(
        f"{HOLDINGS}/{holding_id}", json={"shares": 12, "current_price": 210.0}
    ).json()
    assert updated["shares"] == 12.0
    assert updated["current_price"] == 210.0
    assert updated["total_value"] == 2520.0

    assert client.delete(f"{HOLDINGS}/{holding_id}").status_code == 204
    assert client.delete(f"{HOLDINGS}/{holding_id}").status_code == 404


def test_holding_zero_cost_basis_has_no_return_pct(client: TestClient) -> None:
    body = client.post(
        HOLDINGS,
        json={
            "ticker": "FREE",
            "name": "Airdrop",
            "asset_type": "stock",
            "asset_class": "us_equities",
            "shares": 3,
            "avg_cost": 0,
            "current_price": 10,
        },
    ).json()
    assert body["return_amount"] == 30.0
    assert body["return_pct"] is None


def test_holding_validation_error(client: TestClient) -> None:
    response = client.post(
        HOLDINGS,
        json={
            "ticker": "X",
            "name": "Bad",
            "asset_type": "crypto",
            "asset_class": "us_equities",
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_holding_unknown_account_rejected(client: TestClient) -> None:
    response = client.post(
        HOLDINGS,
        json={
            "ticker": "X",
            "name": "Bad",
            "asset_type": "stock",
            "asset_class": "us_equities",
            "account_id": 999,
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "ACCOUNT_NOT_FOUND"


# --------------------------------------------------------------------------- #
# Activity → weighted average cost basis
# --------------------------------------------------------------------------- #
def test_activity_buy_and_sell_update_position(client: TestClient) -> None:
    client.post(
        HOLDINGS,
        json={
            "ticker": "AAPL",
            "name": "Apple Inc.",
            "asset_type": "stock",
            "asset_class": "us_equities",
            "shares": 10,
            "avg_cost": 100.0,
            "current_price": 100.0,
        },
    )

    bought = client.post(
        ACTIVITY,
        json={"action": "BUY", "ticker": "AAPL", "shares": 5, "price": 200.0},
    )
    assert bought.status_code == 201
    assert bought.json()["total"] == 1000.0

    holding = client.get(HOLDINGS).json()["items"][0]
    assert holding["shares"] == 15.0
    # (10 * 100 + 5 * 200) / 15 = 133.33
    assert holding["avg_cost"] == 133.33

    client.post(
        ACTIVITY, json={"action": "SELL", "ticker": "AAPL", "shares": 5, "price": 210.0}
    )
    holding = client.get(HOLDINGS).json()["items"][0]
    assert holding["shares"] == 10.0
    assert holding["avg_cost"] == 133.33

    stream = client.get(ACTIVITY).json()
    assert [entry["action"] for entry in stream] == ["SELL", "BUY"]


def test_activity_unknown_ticker_rejected(client: TestClient) -> None:
    response = client.post(
        ACTIVITY, json={"action": "BUY", "ticker": "ZZZ", "shares": 1, "price": 10.0}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "HOLDING_NOT_FOUND"


def test_activity_deposit_needs_no_ticker(client: TestClient) -> None:
    body = client.post(
        ACTIVITY,
        json={"action": "DEPOSIT", "total": 500.0, "label": "Wire in"},
    ).json()
    assert body["ticker"] is None
    assert body["total"] == 500.0
    assert body["label"] == "Wire in"


# --------------------------------------------------------------------------- #
# Movers & watchlist
# --------------------------------------------------------------------------- #
def test_movers_and_watchlist_modes(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        db.add_all(
            [
                Holding(
                    ticker="AAA",
                    name="Big Move",
                    asset_type="stock",
                    asset_class="us_equities",
                    shares=1,
                    current_price_cents=11000,
                    prev_close_cents=10000,
                ),
                Holding(
                    ticker="BBB",
                    name="Small Move",
                    asset_type="stock",
                    asset_class="us_equities",
                    shares=1,
                    current_price_cents=10100,
                    prev_close_cents=10000,
                ),
                Holding(
                    ticker="WWW",
                    name="Watched",
                    asset_type="etf",
                    asset_class="us_equities",
                    is_watchlist=True,
                    current_price_cents=5000,
                    prev_close_cents=5000,
                ),
            ]
        )
        db.add(
            PriceSnapshot(
                symbol="AAA", snapshot_date=dt.date(2026, 11, 1), close_cents=10500
            )
        )
        db.commit()

    movers = client.get(MOVERS, params={"mode": "movers"}).json()
    assert movers["mode"] == "movers"
    assert [m["ticker"] for m in movers["items"]] == ["AAA", "BBB"]
    assert movers["items"][0]["change_pct"] == 10.0
    assert movers["items"][0]["sparkline"] == [105.0]

    watch = client.get(MOVERS, params={"mode": "watchlist"}).json()
    assert [m["ticker"] for m in watch["items"]] == ["WWW"]


# --------------------------------------------------------------------------- #
# Sync (mocked live feed) & CSV export
# --------------------------------------------------------------------------- #
def _fake_history(rows: dict[str, list[tuple[dt.date, int]]]):
    def fetch(symbol: str, *_args, **_kwargs) -> list[tuple[dt.date, int]]:
        return rows.get(symbol, [])

    return fetch


def test_sync_persists_live_quotes_and_rolls_holding(
    session_factory: sessionmaker[Session], client: TestClient, monkeypatch
) -> None:
    market_data_service.reset_cache()
    with session_factory() as db:
        db.add(
            Holding(
                ticker="AAPL",
                name="Apple Inc.",
                asset_type="stock",
                asset_class="us_equities",
                shares=10,
                avg_cost_cents=15000,
                current_price_cents=18000,
                prev_close_cents=17000,
            )
        )
        db.commit()

    rows = {
        "AAPL": [
            (dt.date(2026, 11, 28), 19_000),
            (dt.date(2026, 11, 29), 19_500),
        ],
        market_data_service.BENCHMARK_SYMBOL: [
            (dt.date(2026, 11, 28), 400_000),
            (dt.date(2026, 11, 29), 410_000),
        ],
    }
    monkeypatch.setattr(market_data_service, "fetch_history", _fake_history(rows))

    body = client.post(SYNC, params={"force": "true"}).json()
    assert body["source"] == "live"
    assert body["updated"] == 2
    assert sorted(body["symbols"]) == ["AAPL", "^GSPC"]

    with session_factory() as db:
        holding = db.query(Holding).filter_by(ticker="AAPL").one()
        assert holding.current_price_cents == 19_500
        assert holding.prev_close_cents == 19_000
        stored = db.query(PriceSnapshot).filter_by(symbol="AAPL").count()
        assert stored == 2

    # A second call inside the TTL window is debounced.
    second = client.post(SYNC).json()
    assert second["updated"] == 0


def test_sync_falls_back_to_cache_when_offline(client: TestClient, monkeypatch) -> None:
    market_data_service.reset_cache()

    def boom(symbol: str, *_args, **_kwargs):
        raise httpx.ConnectError("network down")

    monkeypatch.setattr(market_data_service, "fetch_history", boom)
    body = client.post(SYNC, params={"force": "true"}).json()
    assert body["updated"] == 0
    assert body["symbols"] == []
    assert body["source"] == "cache"
    assert body["updated_at"] is not None


def test_parse_chart_drops_null_closes() -> None:
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1_700_000_000, 1_700_086_400, 1_700_172_800],
                    "indicators": {"quote": [{"close": [100.5, None, 101.25]}]},
                }
            ]
        }
    }
    rows = market_data_service.parse_chart(payload)
    assert [close for _, close in rows] == [10_050, 10_125]


def test_parse_chart_handles_empty_payload() -> None:
    assert market_data_service.parse_chart({}) == []
    assert market_data_service.parse_chart({"chart": {"result": []}}) == []


def test_export_holdings_csv(
    session_factory: sessionmaker[Session], client: TestClient
) -> None:
    with session_factory() as db:
        _seed_portfolio(db)

    response = client.get(EXPORT)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "investments.csv" in response.headers["content-disposition"]
    text = response.text
    assert text.startswith("Ticker,Name,Asset Type,Asset Class")
    assert "\r\n" in text
    # Watchlist entries are never exported.
    assert "WATCH" not in text
    assert "VTI" in text
    # Most valuable first: the cash position ($10,000) leads.
    body_rows = [line for line in text.splitlines() if line][1:]
    assert body_rows[0].startswith("CASH,")
