import datetime as dt
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

if TYPE_CHECKING:
    from app.models.account import Account

AccountType = Literal["checking", "credit", "savings", "brokerage"]


class AccountIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    institution: str | None = Field(default=None, max_length=120)
    account_type: AccountType
    mask_last4: str | None = Field(default=None, max_length=4)
    balance: float = 0
    apy_bps: float = Field(default=0, ge=0)
    is_active: bool = True


class AccountUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    institution: str | None = Field(default=None, max_length=120)
    account_type: AccountType | None = None
    mask_last4: str | None = Field(default=None, max_length=4)
    balance: float | None = None
    apy_bps: float | None = Field(default=None, ge=0)
    is_active: bool | None = None


class AccountOut(BaseModel):
    id: int
    name: str
    institution: str | None
    account_type: AccountType
    mask_last4: str | None
    balance: float
    apy_bps: float
    is_active: bool
    created_at: dt.datetime

    @classmethod
    def from_model(cls, account: "Account") -> "AccountOut":
        return cls(
            id=account.id,
            name=account.name,
            institution=account.institution,
            account_type=cast(AccountType, account.account_type),
            mask_last4=account.mask_last4,
            balance=account.balance_cents / 100,
            apy_bps=account.apy_bps,
            is_active=account.is_active,
            created_at=account.created_at,
        )
