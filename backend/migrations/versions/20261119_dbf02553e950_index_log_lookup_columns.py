"""index log lookup columns

Revision ID: dbf02553e950
Revises: 61a0b4ccdbb5
Create Date: 2026-11-19 10:18:09.957684

The log pages filter and sort on these columns, and the retention purge scans
by timestamp.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "dbf02553e950"
down_revision: str | None = "61a0b4ccdbb5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEXES = (
    ("ix_sys_login_log_login_time", "sys_login_log", "login_time"),
    ("ix_sys_login_log_status", "sys_login_log", "status"),
    ("ix_sys_login_log_user_id", "sys_login_log", "user_id"),
    ("ix_sys_operation_log_operation_time", "sys_operation_log", "operation_time"),
    ("ix_sys_operation_log_status", "sys_operation_log", "status"),
    ("ix_sys_operation_log_user_id", "sys_operation_log", "user_id"),
)


def upgrade() -> None:
    for name, table, column in INDEXES:
        op.create_index(name, table, [column], unique=False)


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
