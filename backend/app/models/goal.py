from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class Goal(Base):
    """A savings goal with a target amount and a monthly allocation."""

    __tablename__ = "goals"

    __table_args__ = (
        CheckConstraint("horizon_type IN ('short', 'long')", name="ck_goal_horizon"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    name: Mapped[str] = mapped_column(String, nullable=False)
    icon: Mapped[str] = mapped_column(String, nullable=False, server_default=text("''"))
    horizon_type: Mapped[str] = mapped_column(String, nullable=False)

    target_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    current_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    monthly_allocation_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id"), nullable=True
    )

    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), nullable=False
    )

    contributions: Mapped[list["GoalContribution"]] = relationship(
        back_populates="goal",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class GoalContribution(Base):
    """A deposit into a goal, automated or manual."""

    __tablename__ = "goal_contributions"

    __table_args__ = (
        CheckConstraint(
            "source IN ('automated', 'manual')", name="ck_goal_contribution_source"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    goal_id: Mapped[int] = mapped_column(
        ForeignKey("goals.id", ondelete="CASCADE"), nullable=False
    )

    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    contribution_date: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'automated'")
    )
    note: Mapped[str | None] = mapped_column(String, nullable=True)

    goal: Mapped["Goal"] = relationship(back_populates="contributions")
