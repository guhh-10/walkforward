"""SQLAlchemy-backed repositories.

These adapters reuse the existing ``app.models`` schema and the shared SQLite
database, translating between rows and the rich domain objects in
:mod:`app.desktop.repositories.mappers`.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload, sessionmaker

from app.desktop.domain import account as account_domain
from app.desktop.domain import transaction as txn_domain
from app.desktop.domain.category import Category
from app.desktop.domain.errors import NotFoundError, PersistenceError
from app.desktop.domain.goal import Goal, GoalContribution
from app.desktop.domain.holding import Holding
from app.desktop.repositories.base import Repository
from app.desktop.repositories.mappers import (
    account_to_domain,
    apply_account,
    apply_category,
    apply_goal,
    apply_holding,
    apply_transaction,
    category_to_domain,
    goal_to_domain,
    holding_to_domain,
    transaction_to_domain,
)
from app.models import Account as AccountRow
from app.models import Category as CategoryRow
from app.models import Goal as GoalRow
from app.models import GoalContribution as GoalContributionRow
from app.models import Holding as HoldingRow
from app.models import Transaction as TransactionRow


def _require_id(entity_id: int | None) -> int:
    if entity_id is None:
        raise PersistenceError("Entity has no id; persist it before this operation.")
    return entity_id


class _SessionFactoryMixin:
    """Shares a ``sessionmaker`` with every repository."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory


class CategoryRepository(_SessionFactoryMixin, Repository[Category]):
    def add(self, entity: Category) -> Category:
        with self._session_factory() as db:
            row = CategoryRow()
            apply_category(row, entity)
            db.add(row)
            db.commit()
            db.refresh(row)
            entity.attach_identifier(row.id)
            return entity

    def get(self, entity_id: int) -> Category | None:
        with self._session_factory() as db:
            row = db.get(CategoryRow, entity_id)
            return category_to_domain(row) if row is not None else None

    def list_all(self) -> list[Category]:
        with self._session_factory() as db:
            rows = db.scalars(
                select(CategoryRow).order_by(CategoryRow.type, CategoryRow.name)
            ).all()
            return [category_to_domain(row) for row in rows]

    def update(self, entity: Category) -> Category:
        with self._session_factory() as db:
            row = db.get(CategoryRow, _require_id(entity.identifier))
            if row is None:
                raise NotFoundError(f"Category {entity.identifier} not found.")
            apply_category(row, entity)
            db.commit()
            return entity

    def delete(self, entity_id: int) -> None:
        with self._session_factory() as db:
            row = db.get(CategoryRow, entity_id)
            if row is not None:
                db.delete(row)
                db.commit()


class AccountRepository(_SessionFactoryMixin, Repository[account_domain.Account]):
    def add(self, entity: account_domain.Account) -> account_domain.Account:
        with self._session_factory() as db:
            row = AccountRow()
            apply_account(row, entity)
            db.add(row)
            db.commit()
            db.refresh(row)
            entity.attach_identifier(row.id)
            return entity

    def get(self, entity_id: int) -> account_domain.Account | None:
        with self._session_factory() as db:
            row = db.get(AccountRow, entity_id)
            return account_to_domain(row) if row is not None else None

    def list_all(self) -> list[account_domain.Account]:
        with self._session_factory() as db:
            rows = db.scalars(
                select(AccountRow).order_by(AccountRow.account_type, AccountRow.name)
            ).all()
            return [account_to_domain(row) for row in rows]

    def update(self, entity: account_domain.Account) -> account_domain.Account:
        with self._session_factory() as db:
            row = db.get(AccountRow, _require_id(entity.identifier))
            if row is None:
                raise NotFoundError(f"Account {entity.identifier} not found.")
            apply_account(row, entity)
            db.commit()
            return entity

    def delete(self, entity_id: int) -> None:
        with self._session_factory() as db:
            row = db.get(AccountRow, entity_id)
            if row is not None:
                db.delete(row)
                db.commit()


class TransactionRepository(_SessionFactoryMixin, Repository[txn_domain.Transaction]):
    def add(self, entity: txn_domain.Transaction) -> txn_domain.Transaction:
        with self._session_factory() as db:
            row = TransactionRow()
            apply_transaction(row, entity)
            db.add(row)
            db.commit()
            db.refresh(row)
            entity.attach_identifier(row.id)
            return entity

    def get(self, entity_id: int) -> txn_domain.Transaction | None:
        with self._session_factory() as db:
            stmt = (
                select(TransactionRow)
                .options(joinedload(TransactionRow.category))
                .where(TransactionRow.id == entity_id)
            )
            row = db.scalars(stmt).first()
            return transaction_to_domain(row) if row is not None else None

    def list_all(self) -> list[txn_domain.Transaction]:
        with self._session_factory() as db:
            stmt = (
                select(TransactionRow)
                .options(joinedload(TransactionRow.category))
                .order_by(TransactionRow.txn_date.desc(), TransactionRow.id.desc())
            )
            rows = db.scalars(stmt).unique().all()
            return [transaction_to_domain(row) for row in rows]

    def update(self, entity: txn_domain.Transaction) -> txn_domain.Transaction:
        with self._session_factory() as db:
            row = db.get(TransactionRow, _require_id(entity.identifier))
            if row is None:
                raise NotFoundError(f"Transaction {entity.identifier} not found.")
            apply_transaction(row, entity)
            db.commit()
            return entity

    def delete(self, entity_id: int) -> None:
        with self._session_factory() as db:
            row = db.get(TransactionRow, entity_id)
            if row is not None:
                db.delete(row)
                db.commit()


class GoalRepository(_SessionFactoryMixin, Repository[Goal]):
    def add(self, entity: Goal) -> Goal:
        with self._session_factory() as db:
            row = GoalRow()
            apply_goal(row, entity)
            db.add(row)
            db.commit()
            db.refresh(row)
            entity.attach_identifier(row.id)
            return entity

    def get(self, entity_id: int) -> Goal | None:
        with self._session_factory() as db:
            stmt = (
                select(GoalRow)
                .options(selectinload(GoalRow.contributions))
                .where(GoalRow.id == entity_id)
            )
            row = db.scalars(stmt).first()
            return goal_to_domain(row) if row is not None else None

    def list_all(self) -> list[Goal]:
        with self._session_factory() as db:
            stmt = (
                select(GoalRow)
                .options(selectinload(GoalRow.contributions))
                .order_by(GoalRow.name)
            )
            rows = db.scalars(stmt).unique().all()
            return [goal_to_domain(row) for row in rows]

    def update(self, entity: Goal) -> Goal:
        with self._session_factory() as db:
            row = db.get(GoalRow, _require_id(entity.identifier))
            if row is None:
                raise NotFoundError(f"Goal {entity.identifier} not found.")
            apply_goal(row, entity)
            db.commit()
            return entity

    def delete(self, entity_id: int) -> None:
        with self._session_factory() as db:
            row = db.get(GoalRow, entity_id)
            if row is not None:
                db.delete(row)
                db.commit()

    def add_contribution(
        self, goal_id: int, contribution: GoalContribution
    ) -> GoalContribution:
        with self._session_factory() as db:
            row = GoalContributionRow(
                goal_id=goal_id,
                amount_cents=contribution.amount.cents,
                contribution_date=contribution.date,
                source=contribution.source,
                note=contribution.note,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            contribution.attach_identifier(row.id)
            return contribution


class HoldingRepository(_SessionFactoryMixin, Repository[Holding]):
    def add(self, entity: Holding) -> Holding:
        with self._session_factory() as db:
            row = HoldingRow()
            apply_holding(row, entity)
            db.add(row)
            db.commit()
            db.refresh(row)
            entity.attach_identifier(row.id)
            return entity

    def get(self, entity_id: int) -> Holding | None:
        with self._session_factory() as db:
            row = db.get(HoldingRow, entity_id)
            return holding_to_domain(row) if row is not None else None

    def list_all(self) -> list[Holding]:
        with self._session_factory() as db:
            rows = db.scalars(select(HoldingRow).order_by(HoldingRow.ticker)).all()
            return [holding_to_domain(row) for row in rows]

    def update(self, entity: Holding) -> Holding:
        with self._session_factory() as db:
            row = db.get(HoldingRow, _require_id(entity.identifier))
            if row is None:
                raise NotFoundError(f"Holding {entity.identifier} not found.")
            apply_holding(row, entity)
            db.commit()
            return entity

    def delete(self, entity_id: int) -> None:
        with self._session_factory() as db:
            row = db.get(HoldingRow, entity_id)
            if row is not None:
                db.delete(row)
                db.commit()
