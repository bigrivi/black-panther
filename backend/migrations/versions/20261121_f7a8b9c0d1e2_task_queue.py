"""background task queue

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
Create Date: 2026-11-21 18:40:00.000000

P5-2: database-backed queue with progress, cooperative cancel and result files.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "f7a8b9c0d1e2"
down_revision: str | None = "e6f7a8b9c0d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "sys_task"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("type", sa.String(length=100), nullable=False),
        sa.Column("params", JSON_TYPE, nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'queued'"),
        ),
        sa.Column(
            "progress", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("result", JSON_TYPE, nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_by", sa.BIGINT(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column(
            "attempts", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "max_attempts", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
        sa.Column("locked_by", sa.String(length=100), nullable=True),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.Column(
            "cancel_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sys_task_id", TABLE, ["id"], unique=False)
    op.create_index("ix_sys_task_type", TABLE, ["type"], unique=False)
    op.create_index("ix_sys_task_status", TABLE, ["status"], unique=False)
    op.create_index("ix_sys_task_created_by", TABLE, ["created_by"], unique=False)
    op.create_index(
        "ix_sys_task_status_created", TABLE, ["status", "created_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_sys_task_status_created", table_name=TABLE)
    op.drop_index("ix_sys_task_created_by", table_name=TABLE)
    op.drop_index("ix_sys_task_status", table_name=TABLE)
    op.drop_index("ix_sys_task_type", table_name=TABLE)
    op.drop_index("ix_sys_task_id", table_name=TABLE)
    op.drop_table(TABLE)
