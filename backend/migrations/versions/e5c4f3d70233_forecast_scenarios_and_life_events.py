"""forecast scenarios and life events

Revision ID: e5c4f3d70233
Revises: d4b3e2c6f122
Create Date: 2026-12-02 10:00:03.000000

Adds long-term wealth projection scenarios and their scheduled life events.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5c4f3d70233'
down_revision: Union[str, Sequence[str], None] = 'd4b3e2c6f122'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'forecast_scenarios',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('monthly_savings_cents', sa.Integer(), server_default=sa.text('0'), nullable=False),
        sa.Column('expected_return_pct', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('inflation_pct', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('income_growth_pct', sa.Float(), server_default=sa.text('0'), nullable=False),
        sa.Column('horizon_years', sa.Integer(), server_default=sa.text('30'), nullable=False),
        sa.Column('include_major_outflows', sa.Boolean(), server_default=sa.text('1'), nullable=False),
        sa.Column('is_baseline', sa.Boolean(), server_default=sa.text('0'), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'life_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('scenario_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('icon', sa.String(), server_default=sa.text("''"), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('event_date', sa.Date(), nullable=False),
        sa.Column('is_enabled', sa.Boolean(), server_default=sa.text('1'), nullable=False),
        sa.ForeignKeyConstraint(['scenario_id'], ['forecast_scenarios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('life_events')
    op.drop_table('forecast_scenarios')
