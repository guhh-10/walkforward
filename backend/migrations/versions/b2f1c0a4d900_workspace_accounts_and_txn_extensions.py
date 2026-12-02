"""workspace, accounts and transaction extensions

Revision ID: b2f1c0a4d900
Revises: 8b49894c6746
Create Date: 2026-12-02 10:00:00.000000

Adds the workspace profile and the account registry, and extends ``transactions``
with settlement metadata (``account_id``, ``status``, ``note``, ``txn_time``,
``fee_cents``).

SQLite cannot attach a FOREIGN KEY or CHECK constraint to an existing table
without rebuilding it, which would risk the child rows in ``classifications``.
The new ``transactions`` columns are therefore added in place; the FK and CHECK
remain declared on the SQLAlchemy model (and thus on freshly created databases).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2f1c0a4d900'
down_revision: Union[str, Sequence[str], None] = '8b49894c6746'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'workspace_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_name', sa.String(), server_default=sa.text("'Jane Doe'"), nullable=False),
        sa.Column('user_email', sa.String(), nullable=True),
        sa.Column('currency', sa.String(), server_default=sa.text("'USD'"), nullable=False),
        sa.Column('locale', sa.String(), server_default=sa.text("'en'"), nullable=False),
        sa.Column('monthly_threshold_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('monthly_surplus_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('dashboard_layout_json', sa.Text(), nullable=True),
        sa.CheckConstraint("currency IN ('USD', 'IDR')", name='ck_workspace_currency'),
        sa.CheckConstraint("locale IN ('en', 'id')", name='ck_workspace_locale'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'accounts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('institution', sa.String(), nullable=True),
        sa.Column('account_type', sa.String(), nullable=False),
        sa.Column('mask_last4', sa.String(), nullable=True),
        sa.Column('balance_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('apy_bps', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('1'), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint(
            "account_type IN ('checking', 'credit', 'savings', 'brokerage')",
            name='ck_account_type',
        ),
        sa.PrimaryKeyConstraint('id'),
    )

    op.add_column('transactions', sa.Column('account_id', sa.Integer(), nullable=True))
    op.add_column(
        'transactions',
        sa.Column('status', sa.String(), server_default=sa.text("'CLEARED'"), nullable=False),
    )
    op.add_column('transactions', sa.Column('note', sa.String(), nullable=True))
    op.add_column('transactions', sa.Column('txn_time', sa.Time(), nullable=True))
    op.add_column(
        'transactions',
        sa.Column('fee_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
    )
    op.create_index('idx_txn_date_desc', 'transactions', ['txn_date'], unique=False)
    op.create_index('idx_txn_account', 'transactions', ['account_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('idx_txn_account', table_name='transactions')
    op.drop_index('idx_txn_date_desc', table_name='transactions')
    op.drop_column('transactions', 'fee_cents')
    op.drop_column('transactions', 'txn_time')
    op.drop_column('transactions', 'note')
    op.drop_column('transactions', 'status')
    op.drop_column('transactions', 'account_id')
    op.drop_table('accounts')
    op.drop_table('workspace_settings')
