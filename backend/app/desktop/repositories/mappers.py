"""Translators between SQLAlchemy rows and rich domain objects.

Keeping the mapping here means the domain model never imports SQLAlchemy and
the storage layer never leaks into business rules.
"""

from __future__ import annotations

from app.desktop.domain import account as account_domain
from app.desktop.domain import transaction as txn_domain
from app.desktop.domain.category import Category
from app.desktop.domain.errors import ValidationError
from app.desktop.domain.goal import Goal, GoalContribution
from app.desktop.domain.holding import Holding
from app.desktop.domain.money import Money
from app.models import Account as AccountRow
from app.models import Category as CategoryRow
from app.models import Goal as GoalRow
from app.models import GoalContribution as GoalContributionRow
from app.models import Holding as HoldingRow
from app.models import Transaction as TransactionRow


# --------------------------------------------------------------------------- #
# Row -> domain
# --------------------------------------------------------------------------- #
def category_to_domain(row: CategoryRow) -> Category:
    return Category(
        name=row.name,
        category_type=row.type,
        entity_id=row.id,
        is_default=row.is_default,
    )


def account_to_domain(row: AccountRow) -> account_domain.Account:
    return account_domain.build_account(
        account_type=row.account_type,
        name=row.name,
        balance=Money(row.balance_cents),
        entity_id=row.id,
        institution=row.institution,
        is_active=row.is_active,
        apy_bps=row.apy_bps,
    )


def transaction_to_domain(row: TransactionRow) -> txn_domain.Transaction:
    category = category_to_domain(row.category) if row.category is not None else None
    return txn_domain.build_transaction(
        transaction_type=row.type,
        description=row.description,
        amount=Money(row.amount_cents),
        txn_date=row.txn_date,
        entity_id=row.id,
        category=category,
        account_id=row.account_id,
        note=row.note,
    )


def contribution_to_domain(row: GoalContributionRow) -> GoalContribution:
    return GoalContribution(
        amount=Money(row.amount_cents),
        contribution_date=row.contribution_date,
        source=row.source,
        note=row.note,
        entity_id=row.id,
    )


def goal_to_domain(row: GoalRow) -> Goal:
    goal = Goal(
        name=row.name,
        target=Money(row.target_cents),
        entity_id=row.id,
        current=Money(row.current_cents),
        monthly_allocation=Money(row.monthly_allocation_cents),
        target_date=row.target_date,
        icon=row.icon,
        is_archived=row.is_archived,
    )
    goal.restore_contributions([contribution_to_domain(c) for c in row.contributions])
    return goal


def holding_to_domain(row: HoldingRow) -> Holding:
    return Holding(
        ticker=row.ticker,
        name=row.name,
        shares=row.shares,
        avg_cost=Money(row.avg_cost_cents),
        price=Money(row.current_price_cents),
        entity_id=row.id,
        asset_type=row.asset_type,
        asset_class=row.asset_class,
    )


# --------------------------------------------------------------------------- #
# domain -> row
# --------------------------------------------------------------------------- #
def apply_category(row: CategoryRow, category: Category) -> None:
    row.name = category.name
    row.type = category.category_type
    row.is_default = category.is_default


def apply_account(row: AccountRow, account: account_domain.Account) -> None:
    row.name = account.name
    row.institution = account.institution
    row.account_type = account.account_type
    row.balance_cents = account.balance.cents
    row.apy_bps = account.apy_bps
    row.is_active = account.is_active


def apply_transaction(row: TransactionRow, txn: txn_domain.Transaction) -> None:
    if txn.category is None or txn.category.identifier is None:
        raise ValidationError("A transaction must reference a stored category.")
    row.amount_cents = txn.amount.cents
    row.type = txn.transaction_type
    row.txn_date = txn.date
    row.description = txn.name
    row.note = txn.note
    row.account_id = txn.account_id
    row.category_id = txn.category.identifier
    # Storage-only columns the domain does not model.
    row.fee_cents = 0
    row.status = "CLEARED"


def apply_goal(row: GoalRow, goal: Goal) -> None:
    row.name = goal.name
    row.icon = goal.icon
    row.horizon_type = "short" if goal.target_date is not None else "long"
    row.target_cents = goal.target.cents
    row.current_cents = goal.current.cents
    row.monthly_allocation_cents = goal.monthly_allocation.cents
    row.target_date = goal.target_date
    row.is_archived = goal.is_archived


def apply_holding(row: HoldingRow, holding: Holding) -> None:
    row.ticker = holding.ticker
    row.name = holding.name
    row.asset_type = holding.asset_type
    row.asset_class = holding.asset_class
    row.shares = holding.shares
    row.avg_cost_cents = holding.avg_cost.cents
    row.current_price_cents = holding.price.cents
