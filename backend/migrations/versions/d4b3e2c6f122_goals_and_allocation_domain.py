"""goals and allocation domain

Revision ID: d4b3e2c6f122
Revises: c3a2d1b5e011
Create Date: 2026-12-02 10:00:02.000000

Adds savings goals and their contribution history.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4b3e2c6f122'
down_revision: Union[str, Sequence[str], None] = 'c3a2d1b5e011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'goals',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('icon', sa.String(), server_default=sa.text("''"), nullable=False),
        sa.Column('horizon_type', sa.String(), nullable=False),
        sa.Column('target_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('current_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('monthly_allocation_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('target_date', sa.Date(), nullable=True),
        sa.Column('account_id', sa.Integer(), nullable=True),
        sa.Column('is_archived', sa.Boolean(), server_default=sa.text('0'), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint("horizon_type IN ('short', 'long')", name='ck_goal_horizon'),
        sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'goal_contributions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('goal_id', sa.Integer(), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('contribution_date', sa.Date(), nullable=False),
        sa.Column('source', sa.String(), server_default=sa.text("'automated'"), nullable=False),
        sa.Column('note', sa.String(), nullable=True),
        sa.CheckConstraint(
            "source IN ('automated', 'manual')",
            name='ck_goal_contribution_source',
        ),
        sa.ForeignKeyConstraint(['goal_id'], ['goals.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('goal_contributions')
    op.drop_table('goals')
