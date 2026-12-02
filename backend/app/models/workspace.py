from sqlalchemy import CheckConstraint, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class WorkspaceSettings(Base):
    """The single-row workspace profile: identity, currency and dashboard prefs."""

    __tablename__ = "workspace_settings"

    __table_args__ = (
        CheckConstraint("currency IN ('USD', 'IDR')", name="ck_workspace_currency"),
        CheckConstraint("locale IN ('en', 'id')", name="ck_workspace_locale"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    user_name: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'Jane Doe'")
    )
    user_email: Mapped[str | None] = mapped_column(String, nullable=True)

    currency: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'USD'")
    )
    locale: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'en'")
    )

    monthly_threshold_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    monthly_surplus_cents: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )

    dashboard_layout_json: Mapped[str | None] = mapped_column(Text, nullable=True)
