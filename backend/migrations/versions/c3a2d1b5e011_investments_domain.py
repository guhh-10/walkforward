"""investments domain

Revision ID: c3a2d1b5e011
Revises: b2f1c0a4d900
Create Date: 2026-12-02 10:00:01.000000

Adds holdings, the investment transaction ledger, the daily price snapshot
cache and the asset-allocation targets.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a2d1b5e011'
down_revision: Union[str, Sequence[str], None] = 'b2f1c0a4d900'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'holdings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('account_id', sa.Integer(), nullable=True),
        sa.Column('ticker', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('asset_type', sa.String(), nullable=False),
        sa.Column('asset_class', sa.String(), nullable=False),
        sa.Column('shares', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('avg_cost_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('current_price_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('prev_close_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('is_watchlist', sa.Boolean(), server_default=sa.text('0'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint(
            "asset_type IN ('stock', 'etf', 'bond', 'cash')",
            name='ck_holding_asset_type',
        ),
        sa.CheckConstraint(
            "asset_class IN ('us_equities', 'intl_equities', 'fixed_income', 'cash')",
            name='ck_holding_asset_class',
        ),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'investment_transactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('account_id', sa.Integer(), nullable=True),
        sa.Column('ticker', sa.String(), nullable=True),
        sa.Column('action', sa.String(), nullable=False),
        sa.Column('shares', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('price_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('total_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('label', sa.String(), nullable=True),
        sa.Column('status', sa.String(), nullable=True),
        sa.Column('executed_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint(
            "action IN ('BUY', 'SELL', 'DRIP', 'DEPOSIT', 'WITHDRAWAL')",
            name='ck_investment_action',
        ),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'price_snapshots',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('snapshot_date', sa.Date(), nullable=False),
        sa.Column('close_cents', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('symbol', 'snapshot_date', name='uq_price_symbol_date'),
    )

    op.create_table(
        'asset_allocation_targets',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('asset_class', sa.String(), nullable=False),
        sa.Column('target_pct', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('asset_allocation_targets')
    op.drop_table('price_snapshots')
    op.drop_table('investment_transactions')
    op.drop_table('holdings')
