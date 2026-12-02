from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


class ForecastScenario(Base):
    """A named set of levers driving the long-term wealth projection."""

    __tablename__ = "forecast_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    name: Mapped[str] = mapped_column(String, nullable=False)

    monthly_savings_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    expected_return_pct: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )
    inflation_pct: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )
    income_growth_pct: Mapped[float] = mapped_column(
        Float, nullable=False, server_default=text("0")
    )

    horizon_years: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("30")
    )

    include_major_outflows: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )
    is_baseline: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.current_timestamp(), nullable=False
    )

    life_events: Mapped[list["LifeEvent"]] = relationship(
        back_populates="scenario",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class LifeEvent(Base):
    """A scheduled one-off inflow or outflow in a scenario."""

    __tablename__ = "life_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False
    )

    name: Mapped[str] = mapped_column(String, nullable=False)
    icon: Mapped[str] = mapped_column(String, nullable=False, server_default=text("''"))
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)

    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("1")
    )

    scenario: Mapped["ForecastScenario"] = relationship(back_populates="life_events")
