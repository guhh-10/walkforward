"""Seed the local database with the Workspace v2.0 demo showcase (§7 Phase 7).

Running this on a fresh database produces the exact data the five screens are
designed around, so the app looks like the mockups on first launch:

  - Workspace profile (Jane Doe, USD) with a monthly threshold and surplus
  - 4 accounts (checking, credit, savings, brokerage)
  - ~120 days of daily income/expense transactions on those accounts
  - 14 holdings across every asset class plus a 3-ticker watchlist
  - ~90 business days of price history for every ticker and the ^GSPC benchmark
  - Asset-allocation targets and a recent investment-activity stream
  - 5 savings goals with contribution history
  - A baseline forecast scenario with scheduled life events
  - A handful of `PREDICTED` classifications so "Needs Category" is populated

It writes straight to SQLite through the models (like ``init_db``), so it works
offline and does not need the API server running. The generation is fully
deterministic (seed 42).

Usage (from backend/):
    python -m app.scripts.seed_demo
"""

import datetime as dt
import json
import random
import sys
import urllib.request
from typing import Any
from urllib.error import HTTPError, URLError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import Base, SessionLocal, engine
from app.database.seed import seed_categories
from app.models import (
    Account,
    AssetAllocationTarget,
    Category,
    Classification,
    ForecastScenario,
    Goal,
    GoalContribution,
    Holding,
    InvestmentTransaction,
    LifeEvent,
    PriceSnapshot,
    Transaction,
    WorkspaceSettings,
)

# --------------------------------------------------------------------------- #
# Retained HTTP helpers (still imported by seed_demo_labels / seed_demo_review /
# seed_synthetic, which post incrementally to a running API).
# --------------------------------------------------------------------------- #
# 127.0.0.1, not "localhost": on Windows "localhost" resolves to ::1 first while
# uvicorn listens on IPv4 only, so every request stalls ~2s before falling back.
BASE = "http://127.0.0.1:8000/api"

SEED = 42
BENCHMARK = "^GSPC"
HISTORY_DAYS = 120  # calendar days of daily transactions
PRICE_DAYS = 92  # business days of price history per symbol


def call(method: str, path: str, body: Any = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except HTTPError as exc:
        # HTTPError is a URLError subclass; without this branch a 4xx/5xx would
        # masquerade as "the API is down".
        detail = exc.read().decode(errors="replace")
        sys.exit(f"{method} {path} failed with HTTP {exc.code}: {detail}")
    except URLError:
        sys.exit("Cannot reach the API. Start it first: uvicorn app.main:app --reload")


def month_start(offset: int, today: dt.date) -> dt.date:
    index = today.year * 12 + (today.month - 1) - offset
    return dt.date(index // 12, index % 12 + 1, 1)


def _cents(amount: float) -> int:
    return round(amount * 100)


def _add_months(start: dt.date, months: int) -> dt.date:
    index = start.year * 12 + (start.month - 1) + months
    year, month = divmod(index, 12)
    return dt.date(year, month + 1, 1)


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
# (name, institution, type, mask, balance, apy_bps)
ACCOUNTS: list[tuple[str, str, str, str, float, float]] = [
    ("Chase Checking", "Chase", "checking", "4921", 8_450.00, 0),
    ("Chase Sapphire", "Chase", "credit", "7734", -1_240.00, 0),
    ("Ally Savings", "Ally Bank", "savings", "1023", 24_800.00, 420),
    ("Fidelity Brokerage", "Fidelity", "brokerage", "5520", 128_540.00, 0),
]

# (ticker, name, asset_type, asset_class, shares, avg_cost, end_price)
HOLDINGS: list[tuple[str, str, str, str, float, float, float]] = [
    (
        "VTI",
        "Vanguard Total Stock Market ETF",
        "etf",
        "us_equities",
        120.0,
        210.50,
        268.40,
    ),
    (
        "VXUS",
        "Vanguard Total International ETF",
        "etf",
        "intl_equities",
        80.0,
        58.20,
        62.10,
    ),
    (
        "BND",
        "Vanguard Total Bond Market ETF",
        "etf",
        "fixed_income",
        150.0,
        74.10,
        72.30,
    ),
    (
        "SCHD",
        "Schwab US Dividend Equity ETF",
        "etf",
        "us_equities",
        180.0,
        72.00,
        82.40,
    ),
    ("IEFA", "iShares Core MSCI EAFE ETF", "etf", "intl_equities", 95.0, 68.50, 74.80),
    (
        "TLT",
        "iShares 20+ Year Treasury Bond ETF",
        "etf",
        "fixed_income",
        60.0,
        96.00,
        91.50,
    ),
    ("AAPL", "Apple Inc.", "stock", "us_equities", 40.0, 168.00, 232.50),
    ("MSFT", "Microsoft Corporation", "stock", "us_equities", 25.0, 310.00, 428.10),
    ("NVDA", "NVIDIA Corporation", "stock", "us_equities", 18.0, 480.00, 1_210.00),
    ("GOOGL", "Alphabet Inc.", "stock", "us_equities", 30.0, 125.00, 178.20),
    ("AMZN", "Amazon.com Inc.", "stock", "us_equities", 20.0, 145.00, 205.70),
    ("O", "Realty Income Corporation", "stock", "us_equities", 90.0, 58.00, 61.30),
    (
        "VWO",
        "Vanguard FTSE Emerging Markets ETF",
        "etf",
        "intl_equities",
        200.0,
        42.00,
        45.80,
    ),
    (
        "FDRXX",
        "Fidelity Government Cash Reserves",
        "cash",
        "cash",
        12_500.0,
        1.00,
        1.00,
    ),
]

# (ticker, name, asset_type, asset_class, end_price)
WATCHLIST: list[tuple[str, str, str, str, float]] = [
    ("TSLA", "Tesla Inc.", "stock", "us_equities", 248.50),
    ("ARKK", "ARK Innovation ETF", "etf", "us_equities", 52.30),
    ("SMH", "VanEck Semiconductor ETF", "etf", "us_equities", 245.70),
]

# (asset_class, target_pct)
ALLOCATION_TARGETS: list[tuple[str, float]] = [
    ("us_equities", 55.0),
    ("intl_equities", 20.0),
    ("fixed_income", 20.0),
    ("cash", 5.0),
]

# (ticker, action, shares, price, label, status, days_ago)
ACTIVITY: list[tuple[str, str, float, float, str, str, int]] = [
    ("VTI", "BUY", 10.0, 265.10, "Recurring", "Executed", 4),
    ("BND", "DRIP", 1.35, 72.30, "DRIP", "Settled", 9),
    ("NVDA", "BUY", 2.0, 1_185.00, "Recurring", "Executed", 14),
    ("SCHD", "DRIP", 2.10, 82.40, "DRIP", "Settled", 21),
    ("AAPL", "SELL", 5.0, 229.80, "Limit order", "Completed", 33),
    ("FDRXX", "DEPOSIT", 0.0, 1.00, "ACH Transfer", "Settled", 40),
    ("MSFT", "BUY", 3.0, 415.20, "Recurring", "Completed", 58),
]

# (name, icon, horizon, target, current, monthly_allocation, months_out)
GOALS: list[tuple[str, str, str, float, float, float, int]] = [
    ("Emergency Fund", "shield_lock", "short", 25_000, 15_000, 600, 18),
    ("Japan Trip", "flight_takeoff", "short", 8_000, 3_200, 400, 10),
    ("Home Down Payment", "home_work", "long", 120_000, 42_000, 1_500, 60),
    ("Retirement Boost", "rocket_launch", "long", 500_000, 128_000, 2_000, 180),
    ("Home Renovation", "foundation", "short", 35_000, 9_800, 350, 24),
]

# (name, icon, amount, months_out)
LIFE_EVENTS: list[tuple[str, str, float, int]] = [
    ("Home Down Payment", "home_work", -60_000, 24),
    ("New car purchase", "directions_car", -35_000, 36),
    ("Family inheritance", "redeem", 50_000, 96),
    ("Child education fund", "school", -80_000, 144),
]

# (category, account, [(description, low, high)])
EXPENSES: list[tuple[str, str, list[tuple[str, float, float]]]] = [
    (
        "Groceries",
        "credit",
        [
            ("Whole Foods Market", 45, 180),
            ("Trader Joe's groceries", 30, 120),
            ("Safeway weekly shop", 40, 140),
            ("Costco bulk run", 90, 260),
        ],
    ),
    (
        "Dining/Coffee",
        "credit",
        [
            ("Blue Bottle coffee", 6, 14),
            ("Chipotle lunch", 12, 22),
            ("Sushi dinner", 35, 90),
            ("Local ramen house", 18, 40),
        ],
    ),
    (
        "Transportation",
        "credit",
        [
            ("Uber ride", 9, 42),
            ("Shell fuel", 35, 70),
            ("Metro card top up", 20, 40),
            ("Parking garage", 6, 24),
        ],
    ),
    (
        "Shopping",
        "credit",
        [
            ("Amazon order", 25, 220),
            ("Target household", 30, 150),
            ("Nike sneakers", 60, 160),
            ("IKEA desk lamp", 25, 90),
        ],
    ),
    (
        "Entertainment",
        "credit",
        [
            ("AMC tickets", 18, 45),
            ("Steam game", 15, 60),
            ("Spotify concert", 45, 120),
            ("Bowling night", 20, 55),
        ],
    ),
    (
        "Healthcare",
        "checking",
        [
            ("CVS pharmacy", 12, 90),
            ("Dental checkup", 80, 220),
            ("Vision exam", 60, 150),
        ],
    ),
    (
        "Utilities",
        "checking",
        [
            ("City Power & Light", 70, 140),
            ("Comcast internet", 60, 95),
            ("Verizon wireless", 55, 90),
        ],
    ),
    (
        "Subscriptions",
        "checking",
        [
            ("Netflix subscription", 15, 15),
            ("Spotify Premium", 11, 11),
            ("iCloud storage", 3, 3),
            ("ChatGPT Plus", 20, 20),
        ],
    ),
]

BENCHMARK_LEVEL = 5_600.00


# --------------------------------------------------------------------------- #
# Generation helpers
# --------------------------------------------------------------------------- #
def _business_days(end: dt.date, count: int) -> list[dt.date]:
    days: list[dt.date] = []
    day = end
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day -= dt.timedelta(days=1)
    return sorted(days)


def _price_walk(rng: random.Random, count: int, end_price: float) -> list[float]:
    """A gentle geometric walk scaled so the final close equals `end_price`."""
    values = [1.0]
    for _ in range(count - 1):
        values.append(values[-1] * (1 + rng.gauss(0.0006, 0.011)))
    scale = end_price / values[-1]
    return [round(value * scale, 2) for value in values]


# --------------------------------------------------------------------------- #
# Seeders
# --------------------------------------------------------------------------- #
def _reset(db: Session) -> None:
    """Clear the demo-owned tables so re-running is idempotent."""
    for model in (
        Classification,
        Transaction,
        GoalContribution,
        Goal,
        LifeEvent,
        ForecastScenario,
        InvestmentTransaction,
        Holding,
        PriceSnapshot,
        AssetAllocationTarget,
        Account,
    ):
        db.query(model).delete()
    db.commit()


def _seed_workspace(db: Session) -> WorkspaceSettings:
    ws = WorkspaceSettings(
        user_name="Jane Doe",
        user_email="jane.doe@example.com",
        currency="USD",
        locale="en",
        monthly_threshold_cents=_cents(4_000),
        monthly_surplus_cents=_cents(5_200),
        dashboard_layout_json=None,
    )
    db.add(ws)
    db.flush()
    return ws


def _seed_accounts(db: Session) -> dict[str, Account]:
    accounts: dict[str, Account] = {}
    for name, institution, kind, mask, balance, apy in ACCOUNTS:
        account = Account(
            name=name,
            institution=institution,
            account_type=kind,
            mask_last4=mask,
            balance_cents=_cents(balance),
            apy_bps=apy,
            is_active=True,
        )
        db.add(account)
        accounts[kind] = account
    db.flush()
    return accounts


def _seed_market(
    db: Session,
    holdings_by_ticker: dict[str, Holding],
    rng: random.Random,
    today: dt.date,
) -> None:
    """Write ~90 business days of closes for every ticker and the benchmark."""
    dates = _business_days(today, PRICE_DAYS)
    for symbol, holding in holdings_by_ticker.items():
        closes = _price_walk(rng, len(dates), holding.current_price_cents / 100)
        for day, close in zip(dates, closes, strict=True):
            db.add(
                PriceSnapshot(
                    symbol=symbol, snapshot_date=day, close_cents=_cents(close)
                )
            )
        holding.current_price_cents = _cents(closes[-1])
        holding.prev_close_cents = _cents(closes[-2])

    benchmark = _price_walk(rng, len(dates), BENCHMARK_LEVEL)
    for day, close in zip(dates, benchmark, strict=True):
        db.add(
            PriceSnapshot(
                symbol=BENCHMARK, snapshot_date=day, close_cents=_cents(close)
            )
        )
    db.flush()


def _seed_holdings(db: Session, brokerage: Account) -> dict[str, Holding]:
    rng = random.Random(SEED)
    today = dt.date.today()
    created: dict[str, Holding] = {}

    # Seed portfolios (and the cash sweep) are owned by the brokerage account.
    for ticker, name, kind, asset_class, shares, avg_cost, end_price in HOLDINGS:
        holding = Holding(
            account_id=brokerage.id,
            ticker=ticker,
            name=name,
            asset_type=kind,
            asset_class=asset_class,
            shares=shares,
            avg_cost_cents=_cents(avg_cost),
            current_price_cents=_cents(end_price),
            is_watchlist=False,
        )
        db.add(holding)
        created[ticker] = holding
    for ticker, name, kind, asset_class, end_price in WATCHLIST:
        holding = Holding(
            account_id=None,
            ticker=ticker,
            name=name,
            asset_type=kind,
            asset_class=asset_class,
            shares=0.0,
            avg_cost_cents=0,
            current_price_cents=_cents(end_price),
            is_watchlist=True,
        )
        db.add(holding)
        created[ticker] = holding

    db.flush()
    _seed_market(db, created, rng, today)
    db.flush()
    return created


def _seed_targets(db: Session) -> None:
    for asset_class, target_pct in ALLOCATION_TARGETS:
        db.add(AssetAllocationTarget(asset_class=asset_class, target_pct=target_pct))
    db.flush()


def _seed_activity(
    db: Session, holdings: dict[str, Holding], brokerage: Account, today: dt.date
) -> None:
    for ticker, action, shares, price, label, status, days_ago in ACTIVITY:
        executed = dt.datetime.combine(
            today - dt.timedelta(days=days_ago), dt.time(14, 30)
        )
        db.add(
            InvestmentTransaction(
                account_id=brokerage.id,
                ticker=ticker,
                action=action,
                shares=shares,
                price_cents=_cents(price),
                total_cents=_cents(shares * price) or _cents(25_000),
                label=label,
                status=status,
                executed_at=executed,
            )
        )
    db.flush()


def _seed_goals(
    db: Session, brokerage: Account, rng: random.Random, today: dt.date
) -> None:
    for name, icon, horizon, target, current, monthly, months_out in GOALS:
        goal = Goal(
            name=name,
            icon=icon,
            horizon_type=horizon,
            target_cents=_cents(target),
            current_cents=_cents(current),
            monthly_allocation_cents=_cents(monthly),
            target_date=_add_months(today, months_out),
            account_id=brokerage.id,
            is_archived=False,
        )
        db.add(goal)
        db.flush()
        # A short history of automated monthly deposits ending last month.
        for back in range(4, 0, -1):
            when = _add_months(today.replace(day=1), -back)
            db.add(
                GoalContribution(
                    goal_id=goal.id,
                    amount_cents=_cents(monthly),
                    contribution_date=when,
                    source="automated",
                    note="Auto-transfer",
                )
            )
    db.flush()


def _seed_scenario(db: Session) -> None:
    scenario = ForecastScenario(
        name="Baseline Plan",
        monthly_savings_cents=_cents(5_200),
        expected_return_pct=7.0,
        inflation_pct=2.5,
        income_growth_pct=3.0,
        horizon_years=30,
        include_major_outflows=True,
        is_baseline=True,
    )
    db.add(scenario)
    db.flush()
    for name, icon, amount, months_out in LIFE_EVENTS:
        db.add(
            LifeEvent(
                scenario_id=scenario.id,
                name=name,
                icon=icon,
                amount_cents=_cents(amount),
                event_date=_add_months(today_floor(), months_out),
                is_enabled=True,
            )
        )
    db.flush()


def today_floor() -> dt.date:
    return dt.date.today()


def _seed_transactions(
    db: Session,
    accounts: dict[str, Account],
    cats: dict[tuple[str, str], int],
    rng: random.Random,
    today: dt.date,
) -> list[Transaction]:
    rows: list[Transaction] = []
    start = today - dt.timedelta(days=HISTORY_DAYS - 1)
    weights = _category_weights()
    categories = [cat for cat, _, _ in weights]
    category_weights = [weight for _, weight, _ in weights]

    for offset in range(HISTORY_DAYS):
        day = start + dt.timedelta(days=offset)
        pending = (today - day).days <= 2

        # --- expenses ---
        for _ in range(rng.choice((1, 2, 2, 3))):
            category = rng.choices(categories, weights=category_weights, k=1)[0]
            account_kind, options = _expense_lookup(category)
            description, low, high = rng.choice(options)
            amount = round(rng.uniform(low, high), 2)
            rows.append(
                _txn(
                    kind="expense",
                    amount=amount,
                    day=day,
                    description=description,
                    category_id=cats[("expense", category)],
                    account=accounts[account_kind],
                    status="PENDING" if pending else "CLEARED",
                    rng=rng,
                )
            )

        # --- rent ---
        if day.day == 1:
            rows.append(
                _txn(
                    kind="expense",
                    amount=1_850.00,
                    day=day,
                    description="Bayview Apartments rent",
                    category_id=cats[("expense", "Housing")],
                    account=accounts["checking"],
                    status="CLEARED",
                    rng=rng,
                )
            )

        # --- income ---
        if day.day == 25:
            rows.append(
                _txn(
                    kind="income",
                    amount=6_800.00,
                    day=day,
                    description="Acme Corp payroll",
                    category_id=cats[("income", "Salary")],
                    account=accounts["checking"],
                    status="CLEARED",
                    rng=rng,
                )
            )
        if day.day == 12:
            rows.append(
                _txn(
                    kind="income",
                    amount=round(rng.uniform(600, 1_800), 2),
                    day=day,
                    description="Design retainer — Northwind",
                    category_id=cats[("income", "Freelance")],
                    account=accounts["checking"],
                    status="CLEARED",
                    rng=rng,
                )
            )
        if day.day == 15:
            rows.append(
                _txn(
                    kind="income",
                    amount=120.00,
                    day=day,
                    description="Savings interest",
                    category_id=cats[("income", "Investment")],
                    account=accounts["savings"],
                    status="CLEARED",
                    rng=rng,
                )
            )

    db.add_all(rows)
    db.flush()
    return rows


def _category_weights() -> list[tuple[str, int, list[tuple[str, float, float]]]]:
    weights = {
        "Groceries": 18,
        "Dining/Coffee": 26,
        "Transportation": 18,
        "Shopping": 9,
        "Entertainment": 7,
        "Utilities": 4,
        "Healthcare": 3,
        "Subscriptions": 4,
    }
    return [(cat, weights[cat], opts) for cat, _, opts in EXPENSES]


def _expense_lookup(category: str) -> tuple[str, list[tuple[str, float, float]]]:
    for name, account_kind, options in EXPENSES:
        if name == category:
            return account_kind, options
    raise KeyError(category)


def _txn(
    *,
    kind: str,
    amount: float,
    day: dt.date,
    description: str,
    category_id: int,
    account: Account,
    status: str,
    rng: random.Random,
) -> Transaction:
    return Transaction(
        amount_cents=_cents(amount),
        type=kind,
        txn_date=day,
        txn_time=dt.time(rng.randint(7, 21), rng.choice((0, 15, 30, 45))),
        description=description,
        note=None,
        fee_cents=0,
        status=status,
        account_id=account.id,
        category_id=category_id,
    )


def _seed_predictions(
    db: Session,
    rows: list[Transaction],
    cats: dict[tuple[str, str], int],
    rng: random.Random,
) -> int:
    """Mark a few recent expenses as PREDICTED so 'Needs Category' is populated."""
    recent = [t for t in rows if t.type == "expense"][-40:]
    chosen = rng.sample(recent, k=min(6, len(recent)))
    for txn in chosen:
        db.add(
            Classification(
                transaction_id=txn.id,
                model_version_id=None,
                predicted_category_id=cats[("expense", "Other")],
                predicted_confidence=round(rng.uniform(0.42, 0.74), 4),
                status="PREDICTED",
            )
        )
    db.flush()
    return len(chosen)


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #
def main() -> None:
    rng = random.Random(SEED)
    today = dt.date.today()

    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        print("Seeding default categories...")
        seed_categories(db)

        print("Clearing previous demo data...")
        _reset(db)
        db.query(WorkspaceSettings).delete()
        db.commit()

        cats = {(c.type, c.name): c.id for c in db.scalars(select(Category))}

        print("Seeding workspace, accounts and the portfolio...")
        _seed_workspace(db)
        accounts = _seed_accounts(db)
        holdings = _seed_holdings(db, accounts["brokerage"])
        _seed_targets(db)
        _seed_activity(db, holdings, accounts["brokerage"], today)

        print("Seeding goals and the forecast scenario...")
        _seed_goals(db, accounts["brokerage"], rng, today)
        _seed_scenario(db)

        print(f"Seeding {HISTORY_DAYS} days of daily transactions...")
        rows = _seed_transactions(db, accounts, cats, rng, today)
        predicted = _seed_predictions(db, rows, cats, rng)

        db.commit()

        print(
            f"Done: {len(accounts)} accounts, {len(HOLDINGS)} holdings "
            f"(+{len(WATCHLIST)} watchlist), {len(GOALS)} goals, "
            f"{len(rows)} transactions ({predicted} needs-category), "
            f"{len(LIFE_EVENTS)} life events."
        )


if __name__ == "__main__":
    main()
