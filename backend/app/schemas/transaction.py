import datetime as dt
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, cast

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.classification import ClassificationOut

if TYPE_CHECKING:
    from app.models.transaction import Transaction

TransactionType = Literal["income", "expense"]
SettlementStatus = Literal["CLEARED", "PENDING"]
# A single ``status`` query param accepts both the settlement state of the
# transaction and the ML review state of its classification.
StatusFilter = Literal[
    "CLEARED",
    "PENDING",
    "PREDICTED",
    "CONFIRMED",
    "MANUALLY_CORRECTED",
]


class TransactionIn(BaseModel):
    """Request body for create and update (PUT replaces all fields)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    type: TransactionType
    date: dt.date
    description: str = Field(min_length=1, max_length=500)
    # Optional in the contract (ML fills it later); required until a model exists.
    category_id: int | None = None
    account_id: int | None = None
    settlement_status: SettlementStatus | None = None
    txn_time: dt.time | None = None
    note: str | None = Field(default=None, max_length=500)
    fee: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)


class CategoryUpdate(BaseModel):
    """Body for the inline category pill (PATCH /api/transactions/{id}/category)."""

    category_id: int


class BulkAction(BaseModel):
    """Body for POST /api/transactions/bulk."""

    action: Literal["categorize", "confirm", "delete"]
    ids: list[int] = Field(min_length=1)
    category_id: int | None = None


class BulkResult(BaseModel):
    updated: int


class TransactionOut(BaseModel):
    id: int
    amount: float
    type: TransactionType
    date: dt.date
    txn_time: dt.time | None
    description: str
    note: str | None
    fee: float
    settlement_status: SettlementStatus
    category_id: int
    category_name: str
    account_id: int | None
    account_name: str | None
    account_mask: str | None
    is_future: bool
    classification: ClassificationOut | None = None
    created_at: dt.datetime
    updated_at: dt.datetime

    @classmethod
    def from_model(cls, txn: "Transaction") -> "TransactionOut":
        return cls(
            id=txn.id,
            amount=txn.amount_cents / 100,
            type=cast(TransactionType, txn.type),
            date=txn.txn_date,
            txn_time=txn.txn_time,
            description=txn.description,
            note=txn.note,
            fee=txn.fee_cents / 100,
            settlement_status=cast(SettlementStatus, txn.status),
            category_id=txn.category_id,
            category_name=txn.category.name,
            account_id=txn.account_id,
            account_name=txn.account.name if txn.account else None,
            account_mask=txn.account.mask_last4 if txn.account else None,
            is_future=txn.txn_date > dt.date.today(),
            classification=(
                ClassificationOut.from_model(txn.classification)
                if txn.classification
                else None
            ),
            created_at=txn.created_at,
            updated_at=txn.updated_at,
        )


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int
