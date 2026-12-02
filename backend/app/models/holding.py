from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Holding(Base):
    """A position (or watchlist entry) in a single ticker."""

    __tablename__ = "holdings"

    __table_args__ = (
        CheckConstraint(
            "asset_type IN ('stock', 'etf', 'bond', 'cash')",
            name="ck_holding_asset_type",
        ),
        CheckConstraint(
            "asset_class IN ('us_equities', 'intl_equities', 'fixed_income', 'cash')",
            name="ck_holding_asset_class",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True
    )

    ticker: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    asset_type: Mapped[str] = mapped_column(String, nullable=False)
    asset_class: Mapped[str] = mapped_column(String, nullable=False)

    shares: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )
    avg_cost_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    current_price_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    prev_close_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    is_watchlist: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )


class InvestmentTransaction(Base):
    """A single buy, sell, dividend reinvestment, deposit or withdrawal."""

    __tablename__ = "investment_transactions"

    __table_args__ = (
        CheckConstraint(
            "action IN ('BUY', 'SELL', 'DRIP', 'DEPOSIT', 'WITHDRAWAL')",
            name="ck_investment_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True
    )

    ticker: Mapped[str | None] = mapped_column(String, nullable=True)
    action: Mapped[str] = mapped_column(String, nullable=False)

    shares: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )
    price_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    total_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    label: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str | None] = mapped_column(String, nullable=True)

    executed_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), nullable=False
    )


class PriceSnapshot(Base):
    """A daily closing price for a ticker or the ^GSPC benchmark."""

    __tablename__ = "price_snapshots"

    __table_args__ = (
        UniqueConstraint("symbol", "snapshot_date", name="uq_price_symbol_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    symbol: Mapped[str] = mapped_column(String, nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    close_cents: Mapped[int] = mapped_column(Integer, nullable=False)


class AssetAllocationTarget(Base):
    """The desired weight of an asset class in the portfolio."""

    __tablename__ = "asset_allocation_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    asset_class: Mapped[str] = mapped_column(String, nullable=False)
    target_pct: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )
