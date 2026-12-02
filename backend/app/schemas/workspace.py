from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.models.workspace import WorkspaceSettings

Currency = Literal["USD", "IDR"]
Locale = Literal["en", "id"]


class WorkspaceOut(BaseModel):
    """The single workspace profile; amounts are in major currency units."""

    user_name: str
    user_email: str | None
    currency: Currency
    locale: Locale
    monthly_threshold: float
    monthly_surplus: float
    dashboard_layout: dict[str, object] | None

    @classmethod
    def from_model(
        cls, ws: "WorkspaceSettings", layout: dict[str, object] | None
    ) -> "WorkspaceOut":
        return cls(
            user_name=ws.user_name,
            user_email=ws.user_email,
            currency=cast(Currency, ws.currency),
            locale=cast(Locale, ws.locale),
            monthly_threshold=ws.monthly_threshold_cents / 100,
            monthly_surplus=ws.monthly_surplus_cents / 100,
            dashboard_layout=layout,
        )


class WorkspaceUpdate(BaseModel):
    """Partial update; only the provided fields are changed."""

    model_config = ConfigDict(str_strip_whitespace=True)

    user_name: str | None = Field(default=None, min_length=1, max_length=120)
    user_email: str | None = Field(default=None, max_length=200)
    currency: Currency | None = None
    locale: Locale | None = None
    monthly_threshold: float | None = Field(default=None, ge=0)
    monthly_surplus: float | None = Field(default=None, ge=0)
    dashboard_layout: dict[str, object] | None = None
