"""Expanded deterministic cashflow seed for the short-term forecasting system.

The default demo seed (``seed_demo.py``) carries only ~120 days (~4 complete
months) of transactions, which pins the monthly forecaster to its degraded tier
(naive + MA3 only) and offers no learnable weekly/annual structure for the daily
cone. This script instead generates a **multi-year daily operating-cashflow
ledger** engineered so the existing models can extract signal:

  - a long horizon (36 months by default -> 35 complete months of history), so
    SES (>6 months) and ARIMA (>12 months) are available and well fitted;
  - deterministic recurring items on fixed days (salary, rent, subscriptions,
    utility bills), giving strong month-to-month and day-of-month structure;
  - weekly seasonality (weekend-heavy discretionary spend) for the SARIMAX cone;
  - annual seasonality (a Nov/Dec holiday peak, a Jul/Aug summer bump and a
    Jan/Feb lull) plus a steady inflation / income-growth trend;
  - explicit peak, off-peak and anomalous-event coverage (one-off large
    purchases, refunds, annual bonus);
  - granular transaction-level detail already in the schema: ``txn_time``,
    ``fee_cents``, settlement ``status`` and the owning account.

The script writes straight to SQLite through the models (like ``init_db``), so
it runs offline and needs no API server. Everything is deterministic (seed 42).

Companion metadata (customer segments and external market factors) is emitted as
two CSVs under ``data/``. These are *outside* the DB schema on purpose: the
forecaster reads amounts and dates only, so adding columns would not change any
forecast. They document the drivers behind the ledger for validation and are
regenerated on every run.

Usage (from backend/):
    python -m app.scripts.seed_cashflow
    python -m app.scripts.seed_cashflow --months 48 --no-companion
"""

import argparse
import calendar
import csv
import datetime as dt
import random
import sys
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import DATA_DIR, Base, SessionLocal, engine
from app.database.seed import seed_categories
from app.models import Account, Category, Classification, Transaction
from app.scripts.seed_demo import ACCOUNTS, EXPENSES

SEED = 42
HISTORY_MONTHS = 36  # complete months of history, plus the current partial month
INFLATION = 0.025  # yearly drift on variable spending
INCOME_GROWTH = 0.03  # yearly salary/freelance drift
RENT_STEP = 0.04  # yearly rent escalation
SAVINGS_APY = 0.042  # matches the Ally Savings account fixture
SAVINGS_BALANCE_CENTS = 24_800_00

# Category -> account kind is reused from the demo fixtures (credit for
# discretionary spend, checking for bills).
_ACCOUNT_FOR = {name: account for name, account, _ in EXPENSES}


# --------------------------------------------------------------------------- #
# Ledger row + companion metadata types
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class LedgerRow:
    """One generated transaction, before it is written to SQLite."""

    date: dt.date
    type: str  # 'income' | 'expense'
    category: str
    description: str
    amount_cents: int
    txn_time: dt.time
    fee_cents: int
    status: str  # 'CLEARED' | 'PENDING'
    account_kind: str  # 'checking' | 'credit' | 'savings'
    segment: str  # customer segment, for the companion CSV only


@dataclass(frozen=True)
class SegmentSpec:
    """A customer segment: the predictable unit behind a family of cashflows."""

    segment: str
    description: str
    payment_cadence: str
    typical_day: str
    volatility: str
    predictability: float  # 0-1, how forecastable the cashflow is


@dataclass(frozen=True)
class MarketFactor:
    """One month of external operating conditions aligned to the ledger."""

    month: str  # YYYY-MM
    inflation_index: float  # 100 = ledger start
    consumer_confidence_index: float
    seasonal_demand_index: float  # 100 = an average month
    fuel_price_index: float
    retail_sales_index: float


SEGMENTS: tuple[SegmentSpec, ...] = (
    SegmentSpec(
        "salary",
        "Primary salaried income",
        "monthly, day 25 (+ Jan raise)",
        "25",
        "very low",
        0.97,
    ),
    SegmentSpec(
        "gig",
        "Freelance / contract income",
        "monthly, near day 12 (not every month)",
        "12",
        "high",
        0.55,
    ),
    SegmentSpec(
        "investment",
        "Savings interest and dividends",
        "monthly, day 15",
        "15",
        "low",
        0.88,
    ),
    SegmentSpec(
        "housing",
        "Rent and housing costs",
        "monthly, day 1",
        "1",
        "very low",
        0.96,
    ),
    SegmentSpec(
        "utility",
        "Utility and telecom bills",
        "monthly, days 3-8",
        "3-8",
        "low (weather-driven)",
        0.78,
    ),
    SegmentSpec(
        "subscription",
        "Recurring digital subscriptions",
        "monthly, fixed days",
        "3-15",
        "very low",
        0.94,
    ),
    SegmentSpec(
        "household",
        "Groceries and healthcare",
        "weekly, weekend-biased",
        "1-31",
        "medium",
        0.66,
    ),
    SegmentSpec(
        "discretionary",
        "Dining, transport, shopping, entertainment",
        "weekly, weekend-biased",
        "1-31",
        "high + seasonal",
        0.52,
    ),
    SegmentSpec(
        "anomaly",
        "One-off anomalous events (large purchases, refunds)",
        "irregular",
        "n/a",
        "very high",
        0.20,
    ),
)

# Fixed recurring subscriptions: (merchant, description, day, amount).
SUBSCRIPTIONS: tuple[tuple[str, str, int, float], ...] = (
    ("Netflix", "Netflix subscription", 3, 15.49),
    ("Spotify", "Spotify Premium", 8, 11.99),
    ("Apple", "iCloud storage", 15, 2.99),
    ("OpenAI", "ChatGPT Plus", 5, 20.00),
)

# Recurring merchant pools per discretionary/household category, reused from the
# demo fixtures. Each entry is (description, low, high).
_SPOTS: dict[str, list[tuple[str, float, float]]] = {
    name: options for name, _account, options in EXPENSES
}


# --------------------------------------------------------------------------- #
# Seasonality + drivers
# --------------------------------------------------------------------------- #
def seasonal_demand(month: int) -> float:
    """Annual spending seasonality: Nov/Dec holiday peak, Jan/Feb lull."""
    return {
        1: 0.95, 2: 0.92, 3: 0.98, 4: 1.00, 5: 1.02, 6: 1.06,
        7: 1.08, 8: 1.05, 9: 1.00, 10: 1.02, 11: 1.15, 12: 1.25,
    }[month]  # fmt: skip


def utility_weather(month: int) -> float:
    """Utility bill seasonality: heating in winter, cooling in summer."""
    return {
        1: 1.30, 2: 1.25, 3: 1.05, 4: 0.95, 5: 0.90, 6: 1.00,
        7: 1.20, 8: 1.20, 9: 1.05, 10: 0.95, 11: 1.05, 12: 1.25,
    }[month]  # fmt: skip


def _cents(amount: float) -> int:
    return round(amount * 100)


def _month_span(today: dt.date, months: int) -> list[tuple[int, int]]:
    """The last `months` calendar months ending with today's month."""
    end = today.year * 12 + (today.month - 1)
    return [(i // 12, i % 12 + 1) for i in range(end - months + 1, end + 1)]


def _weekend_bias(rng: random.Random, year: int, month: int) -> dt.date:
    """A day in the month, weighted towards weekends (for discretionary spend)."""
    dim = calendar.monthrange(year, month)[1]
    weights = [2.2 if dt.date(year, month, d).weekday() >= 5 else 1.0
               for d in range(1, dim + 1)]  # fmt: skip
    return dt.date(year, month, rng.choices(range(1, dim + 1), weights)[0])


def _weekday_bias(rng: random.Random, year: int, month: int) -> dt.date:
    """A weekday in the month (for commuting / coffee-style spend)."""
    dim = calendar.monthrange(year, month)[1]
    days = [d for d in range(1, dim + 1)
            if dt.date(year, month, d).weekday() < 5]  # fmt: skip
    return dt.date(year, month, rng.choice(days))


def _fixed(year: int, month: int, day: int) -> dt.date:
    return dt.date(year, month, min(day, calendar.monthrange(year, month)[1]))


# --------------------------------------------------------------------------- #
# Generation
# --------------------------------------------------------------------------- #
def generate_rows(
    today: dt.date, months: int = HISTORY_MONTHS, seed: int = SEED
) -> list[LedgerRow]:
    """A deterministic multi-year operating-cashflow ledger ending at `today`.

    Rows dated after `today` are dropped, so the current month is partial.
    """
    rng = random.Random(seed)
    rows: list[LedgerRow] = []
    for index, (year, month) in enumerate(_month_span(today, months)):
        rows.extend(_month_rows(rng, year, month, index))
    rows = [row for row in rows if row.date <= today]
    return sorted(rows, key=lambda r: (r.date, r.txn_time, r.type, r.category))


def _month_rows(
    rng: random.Random, year: int, month: int, index: int
) -> list[LedgerRow]:
    drift = 1 + INFLATION * index / 12
    income_drift = 1 + INCOME_GROWTH * index / 12
    season = seasonal_demand(month)
    dec = month == 12
    out: list[LedgerRow] = []

    def add(
        *,
        kind: str,
        amount: float,
        day: dt.date,
        description: str,
        category: str,
        segment: str,
        account_kind: str,
        fee: float = 0.0,
        txn_time: dt.time | None = None,
    ) -> None:
        when = txn_time or dt.time(rng.randint(7, 21), rng.choice((0, 15, 30, 45)))
        status = "PENDING" if (dt.date.today() - day).days <= 2 else "CLEARED"
        out.append(
            LedgerRow(
                date=day,
                type=kind,
                category=category,
                description=description,
                amount_cents=_cents(round(amount, 2)),
                txn_time=when,
                fee_cents=_cents(fee),
                status=status,
                account_kind=account_kind,
                segment=segment,
            )
        )

    def spend(
        category: str, count: int, scale: float = 1.0, *, weekend: bool = True
    ) -> None:
        spots = _SPOTS[category]
        # Favour cheaper merchants so the monthly total stays in a realistic
        # band; the 1/high weighting mirrors how small purchases dominate count.
        weights = [1.0 / max(1.0, option[2]) for option in spots]
        account_kind = _ACCOUNT_FOR[category]
        segment = (
            "household"
            if category in ("Groceries", "Healthcare")
            else ("discretionary")
        )
        for _ in range(count):
            description, lo, hi = rng.choices(spots, weights)[0]
            mid = lo + (hi - lo) * 0.45
            amount = rng.triangular(lo, hi, mid) * scale * season * drift
            day = (
                _weekend_bias(rng, year, month)
                if weekend
                else _weekday_bias(rng, year, month)
            )
            add(
                kind="expense",
                amount=amount,
                day=day,
                description=description,
                category=category,
                segment=segment,
                account_kind=account_kind,
            )

    # --- fixed recurring expenses ---
    add(
        kind="expense",
        amount=1_850.00 * (1 + RENT_STEP) ** (index / 12),
        day=_fixed(year, month, 1),
        description="Bayview Apartments rent",
        category="Housing",
        segment="housing",
        account_kind="checking",
        txn_time=dt.time(8, 0),
    )
    for _merchant, description, day, amount in SUBSCRIPTIONS:
        add(
            kind="expense",
            amount=amount,
            day=_fixed(year, month, day),
            description=description,
            category="Subscriptions",
            segment="subscription",
            account_kind="checking",
            txn_time=dt.time(6, 0),
        )
    for day in sorted(rng.sample(range(3, 9), 3)):
        add(
            kind="expense",
            amount=rng.uniform(70, 140) * utility_weather(month) * drift,
            day=_fixed(year, month, day),
            description=rng.choice(
                ("City Power & Light", "Comcast internet", "Verizon wireless")
            ),
            category="Utilities",
            segment="utility",
            account_kind="checking",
        )

    # --- variable spend, weekend-biased ---
    spend("Groceries", rng.choice((5, 6, 6, 7, 8)))
    spend("Dining/Coffee", round(rng.randint(12, 18) * (1.25 if dec else 1.0)))
    spend("Transportation", rng.randint(12, 19), weekend=False)
    spend("Shopping", rng.randint(2, 4), 1.35 if dec else 1.0)
    spend("Entertainment", rng.choice((2, 3, 4, 5)))
    spend("Healthcare", rng.choices((0, 1, 2, 3), (25, 40, 25, 10))[0], weekend=False)

    # --- anomalous events (one-offs) ---
    if rng.random() < 0.15:  # a large irregular purchase
        add(
            kind="expense",
            amount=rng.uniform(800, 2_600) * drift,
            day=_weekend_bias(rng, year, month),
            description=rng.choice(
                (
                    "Home appliance replacement",
                    "Emergency car repair",
                    "Last-minute flight",
                    "Annual insurance premium",
                ),
            ),
            category=rng.choice(("Shopping", "Housing", "Transportation")),
            segment="anomaly",
            account_kind=_ACCOUNT_FOR.get("Shopping", "credit"),
        )
    if rng.random() < 0.12:  # a refund / reimbursement
        add(
            kind="income",
            amount=rng.uniform(25, 420),
            day=_weekday_bias(rng, year, month),
            description=rng.choice(
                (
                    "Return refund — Amazon",
                    "Insurance reimbursement",
                    "Rebate check",
                    "Overpayment refund",
                ),
            ),
            category="Other",
            segment="anomaly",
            account_kind="checking",
        )

    # --- income ---
    add(
        kind="income",
        amount=6_800.00 * income_drift,
        day=_fixed(year, month, 25),
        description="Acme Corp payroll",
        category="Salary",
        segment="salary",
        account_kind="checking",
        txn_time=dt.time(9, 0),
    )
    if rng.random() < 0.65:
        add(
            kind="income",
            amount=rng.uniform(600, 1_800) * income_drift,
            day=_fixed(year, month, rng.randint(11, 13)),
            description="Design retainer — Northwind",
            category="Freelance",
            segment="gig",
            account_kind="checking",
        )
    add(
        kind="income",
        amount=SAVINGS_BALANCE_CENTS / 100 * SAVINGS_APY / 12,
        day=_fixed(year, month, 15),
        description="Savings interest",
        category="Investment",
        segment="investment",
        account_kind="savings",
        txn_time=dt.time(6, 0),
    )
    if dec and rng.random() < 0.8:  # annual bonus in December
        add(
            kind="income",
            amount=6_800.00 * income_drift * rng.choice((0.5, 1.0)),
            day=_fixed(year, month, 28),
            description="Year-end performance bonus",
            category="Salary",
            segment="salary",
            account_kind="checking",
            txn_time=dt.time(9, 0),
        )
    return out


def market_factors(today: dt.date, months: int = HISTORY_MONTHS) -> list[MarketFactor]:
    """External operating conditions, one row per ledger month (deterministic)."""
    out: list[MarketFactor] = []
    for index, (year, month) in enumerate(_month_span(today, months)):
        years = index / 12
        cci = 100 + 6 * (seasonal_demand(month) - 1) - 1.5 * (month in (1, 2))
        out.append(
            MarketFactor(
                month=f"{year:04d}-{month:02d}",
                inflation_index=round(100 * (1 + INFLATION) ** years, 2),
                consumer_confidence_index=round(cci, 2),
                seasonal_demand_index=round(seasonal_demand(month) * 100, 2),
                fuel_price_index=round(
                    100 * (1 + INFLATION) ** years * utility_weather(month), 2
                ),
                retail_sales_index=round(100 * seasonal_demand(month) ** 1.4, 2),
            )
        )
    return out


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #
def _ensure_accounts(db: Session) -> dict[str, Account]:
    """Get-or-create the demo accounts so the seed composes with seed_demo."""
    existing = {
        account.account_type: account for account in db.scalars(select(Account))
    }
    for name, institution, kind, mask, balance, apy in ACCOUNTS:
        if kind not in existing:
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
            existing[kind] = account
    db.flush()
    return existing


def _reset_transactions(db: Session) -> None:
    """Clear prior transactions so re-running is idempotent.

    Only the ledger is reset; accounts, holdings, goals and scenarios owned by
    other seeds are left untouched.
    """
    db.query(Classification).delete()
    db.query(Transaction).delete()
    db.commit()


def _insert(db: Session, rows: Sequence[LedgerRow]) -> int:
    cats = {(c.type, c.name): c.id for c in db.scalars(select(Category))}
    accounts = _ensure_accounts(db)
    missing = sorted({(row.type, row.category) for row in rows} - cats.keys())
    if missing:
        listed = ", ".join(f"{cat} ({kind})" for kind, cat in missing)
        sys.exit(f"Unknown categories (run python -m app.scripts.init_db): {listed}")
    for row in rows:
        db.add(
            Transaction(
                amount_cents=row.amount_cents,
                type=row.type,
                txn_date=row.date,
                txn_time=row.txn_time,
                description=row.description,
                note=None,
                fee_cents=row.fee_cents,
                status=row.status,
                account_id=accounts[row.account_kind].id,
                category_id=cats[(row.type, row.category)],
            )
        )
    db.commit()
    return len(rows)


def _write_companion(
    rows: Sequence[LedgerRow], factors: Sequence[MarketFactor]
) -> None:
    """Emit the two companion CSVs under data/ (regenerated on every run)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    segments_path = DATA_DIR / "cashflow_segments.csv"
    with segments_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "segment",
                "description",
                "payment_cadence",
                "typical_day",
                "volatility",
                "predictability",
            ]
        )
        for spec in SEGMENTS:
            writer.writerow(
                [
                    spec.segment,
                    spec.description,
                    spec.payment_cadence,
                    spec.typical_day,
                    spec.volatility,
                    spec.predictability,
                ]
            )
    factors_path = DATA_DIR / "cashflow_market_factors.csv"
    with factors_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "month",
                "inflation_index",
                "consumer_confidence_index",
                "seasonal_demand_index",
                "fuel_price_index",
                "retail_sales_index",
            ]
        )
        for factor in factors:
            writer.writerow(
                [
                    factor.month,
                    factor.inflation_index,
                    factor.consumer_confidence_index,
                    factor.seasonal_demand_index,
                    factor.fuel_price_index,
                    factor.retail_sales_index,
                ]
            )
    print(f"Companion metadata: {segments_path.name}, {factors_path.name}")


def summarize(rows: Sequence[LedgerRow]) -> str:
    start, end = rows[0].date, rows[-1].date
    expense = sum(r.amount_cents for r in rows if r.type == "expense")
    income = sum(r.amount_cents for r in rows if r.type == "income")
    return (
        f"{len(rows)} transactions over {(end - start).days + 1} days "
        f"({start} .. {end}); income ${income / 100:,.0f}, "
        f"expenses ${expense / 100:,.0f}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--months", type=int, default=HISTORY_MONTHS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--no-companion",
        action="store_true",
        help="skip writing the companion segment / market-factor CSVs",
    )
    args = parser.parse_args(argv)

    today = dt.date.today()
    rows = generate_rows(today, args.months, args.seed)

    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        print("Seeding default categories...")
        seed_categories(db)
        print("Clearing previous transactions...")
        _reset_transactions(db)
        print(f"Inserting {args.months} months of daily transactions...")
        count = _insert(db, rows)

    print(summarize(rows))
    print(f"Inserted {count} transactions.")
    if not args.no_companion:
        _write_companion(rows, market_factors(today, args.months))
    return 0


if __name__ == "__main__":
    sys.exit(main())
