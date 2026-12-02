from datetime import date, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.category import Category
    from app.models.classification import Classification

from app.database.connection import Base


class Transaction(Base):
    __tablename__ = "transactions"

    __table_args__ = (
        CheckConstraint(
            "amount_cents > 0",
            name="ck_transaction_amount_positive",
        ),
        CheckConstraint(
            "type IN ('income', 'expense')",
            name="ck_transaction_type",
        ),
        CheckConstraint(
            "status IN ('CLEARED', 'PENDING')",
            name="ck_transaction_status",
        ),
        Index("idx_txn_type_date", "type", "txn_date"),
        Index("idx_txn_category", "category_id"),
        Index("idx_txn_date_desc", "txn_date"),
        Index("idx_txn_account", "account_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    amount_cents: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    type: Mapped[str] = mapped_column(String, nullable=False)
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    txn_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    description: Mapped[str] = mapped_column(String, nullable=False)
    note: Mapped[str | None] = mapped_column(String, nullable=True)

    fee_cents: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )

    # Settlement status, distinct from classifications.status (the ML review state).
    status: Mapped[str] = mapped_column(
        String,
        nullable=False,
        server_default=text("'CLEARED'"),
    )

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"),
        nullable=True,
    )

    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=False,
    )

    category: Mapped["Category"] = relationship(back_populates="transactions")

    account: Mapped["Account | None"] = relationship()

    classification: Mapped["Classification | None"] = relationship(
        back_populates="transaction",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
