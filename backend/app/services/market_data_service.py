"""Live quote & benchmark sync (§2.2 decision 4, §4.3 `POST /api/investments/sync`).

Fetches daily closes for every holding ticker plus the `^GSPC` (S&P 500)
benchmark over the public Yahoo Finance chart endpoint, persists them into
`price_snapshots`, and rolls the two most recent closes onto each holding so the
UI's sparkline, day-change and portfolio curve all read from one cache.

Failures never break the request: when the network is unavailable the service
falls back to whatever is already stored and reports `source="cache"`.
"""

import datetime as dt
from urllib.parse import quote

import httpx
from sqlalchemy.orm import Session

from app.repositories import investment_repository
from app.schemas.investment import SyncOut, SyncSource

BENCHMARK_SYMBOL = "^GSPC"
DEFAULT_HISTORY_DAYS = 30
SPARKLINE_DAYS = 90
# A sync younger than this is considered fresh; an explicit refresh bypasses it.
TTL_MINUTES = 10
HTTP_TIMEOUT_SECONDS = 6.0

_BASE_URL = "https://query1.finance.yahoo.com/v8/finance/chart"


# In-memory TTL cache. The app is a single-user local process, so a module-level
# timestamp is enough and keeps `price_snapshots` free of an extra column.
_last_sync_at: dt.datetime | None = None
_last_source: SyncSource = "cache"


def reset_cache() -> None:
    """Drop the TTL state; used by tests to start from a cold cache."""
    global _last_sync_at, _last_source
    _last_sync_at = None
    _last_source = "cache"


def _now() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


def _chart_url(symbol: str, days: int, now: dt.datetime) -> str:
    end = int(now.replace(tzinfo=dt.UTC).timestamp())
    start = end - days * 86_400
    return f"{_BASE_URL}/{quote(symbol)}?period1={start}&period2={end}&interval=1d"


def parse_chart(payload: dict) -> list[tuple[dt.date, int]]:
    """`(date, close_cents)` rows, oldest first, from a Yahoo chart payload.

    Rows with a null close (Yahoo emits them for halted sessions) are dropped.
    """
    results = (payload.get("chart") or {}).get("result") or []
    if not results:
        return []
    result = results[0]
    timestamps = result.get("timestamp") or []
    quotes = (result.get("indicators") or {}).get("quote") or []
    if not quotes:
        return []
    closes = quotes[0].get("close") or []
    rows: list[tuple[dt.date, int]] = []
    for ts, close in zip(timestamps, closes, strict=False):
        if close is None:
            continue
        day = dt.datetime.fromtimestamp(int(ts), dt.UTC).date()
        rows.append((day, round(float(close) * 100)))
    rows.sort(key=lambda row: row[0])
    return rows


def fetch_history(
    symbol: str, days: int = DEFAULT_HISTORY_DAYS, now: dt.datetime | None = None
) -> list[tuple[dt.date, int]]:
    """Daily closes for `symbol` (the network seam tests monkeypatch)."""
    moment = now or _now()
    with httpx.Client(timeout=HTTP_TIMEOUT_SECONDS) as client:
        response = client.get(_chart_url(symbol, days, moment))
        response.raise_for_status()
        return parse_chart(response.json())


def _symbols(db: Session) -> list[str]:
    """Every distinct ticker, watchlist included (they feed the movers cards)."""
    tickers: list[str] = []
    for holding in investment_repository.list_holdings(db):
        if holding.ticker not in tickers:
            tickers.append(holding.ticker)
    tickers.append(BENCHMARK_SYMBOL)
    return tickers


def _apply_holding(db: Session, holding, rows: list[tuple[dt.date, int]]) -> None:
    """Roll the newest closes onto a position and cache the whole history."""
    for day, close_cents in rows:
        investment_repository.upsert_snapshot(db, holding.ticker, day, close_cents)
    latest_close = rows[-1][1]
    if len(rows) >= 2:
        holding.prev_close_cents = rows[-2][1]
    elif holding.current_price_cents:
        holding.prev_close_cents = holding.current_price_cents
    holding.current_price_cents = latest_close


def sync(db: Session, *, force: bool = False) -> SyncOut:
    """Refresh every ticker plus the benchmark, honouring the TTL unless forced.

    The fetch is skipped while the cache is fresh; `force=True` is the manual
    refresh trigger. Symbols that fail to fetch are simply left on their cached
    values, so a partial outage still updates whatever came back.
    """
    global _last_sync_at, _last_source

    now = _now()
    if (
        not force
        and _last_sync_at is not None
        and now - _last_sync_at < dt.timedelta(minutes=TTL_MINUTES)
    ):
        return SyncOut(
            updated=0, symbols=[], source=_last_source, updated_at=_last_sync_at
        )

    holdings = investment_repository.list_holdings(db)
    symbols = _symbols(db)
    updated = 0
    fetched: list[str] = []

    for symbol in symbols:
        try:
            rows = fetch_history(symbol, SPARKLINE_DAYS, now)
        except (httpx.HTTPError, ValueError, KeyError):
            continue
        if not rows:
            continue
        fetched.append(symbol)
        updated += 1
        for holding in holdings:
            if holding.ticker == symbol:
                _apply_holding(db, holding, rows)
                break
        else:
            # Benchmark (or an unknown symbol): cache the history only.
            for day, close_cents in rows:
                investment_repository.upsert_snapshot(db, symbol, day, close_cents)

    db.commit()
    source: SyncSource = "live" if fetched else "cache"
    _last_sync_at = now
    _last_source = source
    return SyncOut(updated=updated, symbols=fetched, source=source, updated_at=now)
