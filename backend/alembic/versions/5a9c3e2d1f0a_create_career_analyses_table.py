"""create_career_analyses_table

Revision ID: 5a9c3e2d1f0a
Revises: 4f8e9a1b2c3d
Create Date: 2026-12-04 20:28:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision: str = "5a9c3e2d1f0a"
down_revision: Union[str, Sequence[str], None] = "4f8e9a1b2c3d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create career_analyses table idempotently for fresh PostgreSQL deployments."""
    conn = op.get_bind()
    insp = inspect(conn)
    if "career_analyses" not in insp.get_table_names():
        op.create_table(
            "career_analyses",
            sa.Column("id", sa.String(), nullable=False),
            sa.Column("user_id", sa.String(), nullable=False),
            sa.Column("target_role", sa.String(), nullable=False),
            sa.Column("location", sa.String(), nullable=False),
            sa.Column("resume_analysis", sa.JSON(), nullable=True),
            sa.Column("market_analysis", sa.JSON(), nullable=True),
            sa.Column("roadmap", sa.JSON(), nullable=True),
            sa.Column("linkedin_strategy", sa.JSON(), nullable=True),
            sa.Column("executive_summary", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )


def downgrade() -> None:
    """Drop career_analyses table if present."""
    conn = op.get_bind()
    insp = inspect(conn)
    if "career_analyses" in insp.get_table_names():
        op.drop_table("career_analyses")
