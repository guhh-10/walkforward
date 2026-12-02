import datetime as dt
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.dependencies import get_db
from app.repositories.transaction_repository import TransactionFilters
from app.schemas.transaction import (
    BulkAction,
    BulkResult,
    CategoryUpdate,
    StatusFilter,
    TransactionIn,
    TransactionOut,
    TransactionPage,
    TransactionType,
)
from app.services import transaction_service

router = APIRouter(prefix="/api/transactions", tags=["transactions"])

DbSession = Annotated[Session, Depends(get_db)]

SETTLEMENT_STATUSES = {"CLEARED", "PENDING"}


def _build_filters(
    date_from: dt.date | None,
    date_to: dt.date | None,
    txn_type: str | None,
    category_id: int | None,
    q: str | None,
    status_filter: str | None,
    needs_category: bool,
    account_ids: list[int] | None,
    sort_by: str,
    sort_dir: str,
) -> TransactionFilters:
    """Split the single ``status`` value into settlement vs classification state."""
    settlement_status = status_filter if status_filter in SETTLEMENT_STATUSES else None
    classification_status = (
        status_filter if status_filter not in SETTLEMENT_STATUSES else None
    )
    if needs_category:
        classification_status = "PREDICTED"
    return TransactionFilters(
        date_from=date_from,
        date_to=date_to,
        type=txn_type,
        category_id=category_id,
        q=q,
        status=classification_status,
        settlement_status=settlement_status,
        account_ids=tuple(account_ids or ()),
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(body: TransactionIn, db: DbSession) -> TransactionOut:
    txn = transaction_service.create_transaction(db, body)
    return TransactionOut.from_model(txn)


@router.get("", response_model=TransactionPage)
def list_transactions(
    db: DbSession,
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
    txn_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    category_id: int | None = None,
    q: Annotated[str | None, Query(max_length=500)] = None,
    status_filter: Annotated[StatusFilter | None, Query(alias="status")] = None,
    needs_category: bool = False,
    account_ids: Annotated[list[int] | None, Query()] = None,
    sort_by: Annotated[Literal["date", "amount"], Query()] = "date",
    sort_dir: Annotated[Literal["asc", "desc"], Query()] = "desc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> TransactionPage:
    filters = _build_filters(
        date_from,
        date_to,
        txn_type,
        category_id,
        q,
        status_filter,
        needs_category,
        account_ids,
        sort_by,
        sort_dir,
    )
    items, total = transaction_service.list_transactions(db, filters, page, page_size)
    return TransactionPage(
        items=[TransactionOut.from_model(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/bulk", response_model=BulkResult)
def bulk_transactions(body: BulkAction, db: DbSession) -> BulkResult:
    updated = transaction_service.bulk_action(
        db, body.action, body.ids, body.category_id
    )
    return BulkResult(updated=updated)


@router.get("/export")
def export_transactions(
    db: DbSession,
    date_from: Annotated[dt.date | None, Query(alias="from")] = None,
    date_to: Annotated[dt.date | None, Query(alias="to")] = None,
    txn_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    category_id: int | None = None,
    q: Annotated[str | None, Query(max_length=500)] = None,
    status_filter: Annotated[StatusFilter | None, Query(alias="status")] = None,
    needs_category: bool = False,
    account_ids: Annotated[list[int] | None, Query()] = None,
) -> Response:
    filters = _build_filters(
        date_from,
        date_to,
        txn_type,
        category_id,
        q,
        status_filter,
        needs_category,
        account_ids,
        sort_by="date",
        sort_dir="desc",
    )
    csv_body = transaction_service.export_csv(db, filters)
    return Response(
        content=csv_body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="transactions.csv"'},
    )


@router.get("/{txn_id}", response_model=TransactionOut)
def get_transaction(txn_id: int, db: DbSession) -> TransactionOut:
    return TransactionOut.from_model(transaction_service.get_transaction(db, txn_id))


@router.patch("/{txn_id}/category", response_model=TransactionOut)
def set_transaction_category(
    txn_id: int, body: CategoryUpdate, db: DbSession
) -> TransactionOut:
    txn = transaction_service.set_category(db, txn_id, body.category_id)
    return TransactionOut.from_model(txn)


@router.put("/{txn_id}", response_model=TransactionOut)
def update_transaction(
    txn_id: int, body: TransactionIn, db: DbSession
) -> TransactionOut:
    txn = transaction_service.update_transaction(db, txn_id, body)
    return TransactionOut.from_model(txn)


@router.delete("/{txn_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(txn_id: int, db: DbSession) -> Response:
    transaction_service.delete_transaction(db, txn_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
