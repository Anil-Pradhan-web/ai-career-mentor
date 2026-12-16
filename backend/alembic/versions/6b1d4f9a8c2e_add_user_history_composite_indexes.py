"""Add composite indexes on user history and activity tables

Revision ID: 6b1d4f9a8c2e
Revises: 5a9c3e2d1f0a
Create Date: 2026-12-16 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "6b1d4f9a8c2e"
down_revision: Union[str, Sequence[str], None] = "5a9c3e2d1f0a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COMPOSITE_INDEXES = (
    ("ix_resumes_user_uploaded", "resumes", ["user_id", "uploaded_at"]),
    ("ix_roadmaps_user_created", "career_roadmaps", ["user_id", "created_at"]),
    ("ix_market_user_created", "market_analyses", ["user_id", "created_at"]),
    ("ix_interview_user_created", "interview_sessions", ["user_id", "created_at"]),
    ("ix_activity_user_created", "activity_logs", ["user_id", "created_at"]),
)


def upgrade() -> None:
    """Create composite (user_id, timestamp) indexes idempotently."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    for index_name, table_name, columns in _COMPOSITE_INDEXES:
        if table_name not in existing_tables:
            continue
        existing_indexes = {idx["name"] for idx in insp.get_indexes(table_name)}
        if index_name not in existing_indexes:
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    """Drop composite (user_id, timestamp) indexes idempotently."""
    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_tables = set(insp.get_table_names())

    for index_name, table_name, _columns in reversed(_COMPOSITE_INDEXES):
        if table_name not in existing_tables:
            continue
        existing_indexes = {idx["name"] for idx in insp.get_indexes(table_name)}
        if index_name in existing_indexes:
            op.drop_index(index_name, table_name=table_name)
