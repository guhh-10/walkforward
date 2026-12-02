from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class Account(Base):
    """A checking, credit, savings or brokerage account money is held in."""

    __tablename__ = "accounts"

    __table_args__ = (
        CheckConstraint(
            "account_type IN ('checking', 'credit', 'savings', 'brokerage')",
            name="ck_account_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    name: Mapped[str] = mapped_column(String, nullable=False)
    institution: Mapped[str | None] = mapped_column(String, nullable=True)
    account_type: Mapped[str] = mapped_column(String, nullable=False)
    mask_last4: Mapped[str | None] = mapped_column(String, nullable=True)

    balance_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    apy_bps: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), nullable=False
    )
