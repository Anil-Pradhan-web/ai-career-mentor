"""add_cost_columns_and_executive_summary

Revision ID: 4f8e9a1b2c3d
Revises: 37afd80d5cd7
Create Date: 2026-11-07 15:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = '4f8e9a1b2c3d'
down_revision: Union[str, Sequence[str], None] = '37afd80d5cd7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema idempotently."""
    conn = op.get_bind()
    insp = inspect(conn)
    table_names = insp.get_table_names()

    # Add cost columns to daily_analytics if table exists
    if 'daily_analytics' in table_names:
        da_columns = [col['name'] for col in insp.get_columns('daily_analytics')]
        for col_name in ['groq_cost', 'nvidia_cost', 'google_cost', 'openrouter_cost']:
            if col_name not in da_columns:
                op.add_column(
                    'daily_analytics',
                    sa.Column(col_name, sa.Float(), nullable=True, server_default='0.0'),
                )

    # Add executive_summary to career_analyses if table exists
    if 'career_analyses' in table_names:
        ca_columns = [col['name'] for col in insp.get_columns('career_analyses')]
        if 'executive_summary' not in ca_columns:
            op.add_column(
                'career_analyses',
                sa.Column('executive_summary', sa.JSON(), nullable=True),
            )


def downgrade() -> None:
    """Downgrade schema idempotently."""
    conn = op.get_bind()
    insp = inspect(conn)
    table_names = insp.get_table_names()

    # Drop executive_summary from career_analyses if exists
    if 'career_analyses' in table_names:
        ca_columns = [col['name'] for col in insp.get_columns('career_analyses')]
        if 'executive_summary' in ca_columns:
            op.drop_column('career_analyses', 'executive_summary')

    # Drop cost columns from daily_analytics if exists
    if 'daily_analytics' in table_names:
        da_columns = [col['name'] for col in insp.get_columns('daily_analytics')]
        for col_name in ['openrouter_cost', 'google_cost', 'nvidia_cost', 'groq_cost']:
            if col_name in da_columns:
                op.drop_column('daily_analytics', col_name)
