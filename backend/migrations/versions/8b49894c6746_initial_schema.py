"""initial schema

Revision ID: 8b49894c6746
Revises: 
Create Date: 2026-10-19 16:38:35.292072

The project shipped its first schema via ``Base.metadata.create_all`` before
Alembic was adopted, so a real ``finance.db`` can already contain these tables
without an ``alembic_version`` row. This revision therefore creates each table
only when it is missing, which lets ``alembic upgrade head`` bootstrap both a
fresh database and an existing un-versioned one.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8b49894c6746'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    existing = set(sa.inspect(op.get_bind()).get_table_names())

    if 'categories' not in existing:
        op.create_table('categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('type', sa.String(), nullable=False),
        sa.Column('is_default', sa.Boolean(), server_default=sa.text('0'), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint("type IN ('income', 'expense')", name='ck_category_type'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', 'type', name='uq_category_name_type')
        )

    if 'model_versions' not in existing:
        op.create_table('model_versions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('version_tag', sa.String(), nullable=False),
        sa.Column('algorithm', sa.String(), nullable=False),
        sa.Column('trained_at', sa.DateTime(), nullable=False),
        sa.Column('dataset_size', sa.Integer(), nullable=False),
        sa.Column('train_metrics_json', sa.Text(), nullable=False),
        sa.Column('artifact_path', sa.String(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.text('0'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('version_tag')
        )

    if 'transactions' not in existing:
        op.create_table('transactions',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('amount_cents', sa.Integer(), nullable=False),
        sa.Column('type', sa.String(), nullable=False),
        sa.Column('txn_date', sa.Date(), nullable=False),
        sa.Column('description', sa.String(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint("type IN ('income', 'expense')", name='ck_transaction_type'),
        sa.CheckConstraint('amount_cents > 0', name='ck_transaction_amount_positive'),
        sa.ForeignKeyConstraint(['category_id'], ['categories.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index('idx_txn_category', 'transactions', ['category_id'], unique=False)
        op.create_index('idx_txn_type_date', 'transactions', ['type', 'txn_date'], unique=False)

    if 'classifications' not in existing:
        op.create_table('classifications',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('transaction_id', sa.Integer(), nullable=False),
        sa.Column('model_version_id', sa.Integer(), nullable=True),
        sa.Column('predicted_category_id', sa.Integer(), nullable=False),
        sa.Column('predicted_confidence', sa.Float(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.CheckConstraint("status IN ('PREDICTED', 'CONFIRMED', 'MANUALLY_CORRECTED')", name='ck_classification_status'),
        sa.CheckConstraint('predicted_confidence BETWEEN 0 AND 1', name='ck_classification_confidence'),
        sa.ForeignKeyConstraint(['model_version_id'], ['model_versions.id'], ),
        sa.ForeignKeyConstraint(['predicted_category_id'], ['categories.id'], ),
        sa.ForeignKeyConstraint(['transaction_id'], ['transactions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('transaction_id', name='uq_classification_transaction')
        )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('classifications')
    op.drop_index('idx_txn_type_date', table_name='transactions')
    op.drop_index('idx_txn_category', table_name='transactions')
    op.drop_table('transactions')
    op.drop_table('model_versions')
    op.drop_table('categories')
