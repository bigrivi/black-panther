"""operation log args: JSON -> JSONB on PostgreSQL

Revision ID: b7d1e4c8a2f6
Revises: dbf02553e950
Create Date: 2026-11-19 11:20:00.000000

Plain ``json`` has no equality operator on PostgreSQL, so the log list (which
BetterCRUD runs with ``SELECT DISTINCT``) failed there. ``JSONB`` is comparable
and is what the model now declares; MySQL keeps its ``JSON`` column.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "b7d1e4c8a2f6"
down_revision: str | None = "dbf02553e950"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "sys_operation_log"


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.alter_column(TABLE, "args", type_=JSON_TYPE, existing_type=sa.JSON())


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.alter_column(TABLE, "args", type_=sa.JSON(), existing_type=JSON_TYPE)
