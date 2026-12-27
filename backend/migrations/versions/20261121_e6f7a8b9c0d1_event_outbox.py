"""domain event outbox

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
Create Date: 2026-11-21 18:10:00.000000

P5-1: one row per domain event, written in the business transaction and
delivered by a background dispatcher with bounded exponential retries.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "e6f7a8b9c0d1"
down_revision: str | None = "d5e6f7a8b9c0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "sys_event_outbox"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("entity", sa.String(length=100), nullable=True),
        sa.Column("entity_id", sa.BIGINT(), nullable=True),
        sa.Column("payload", JSON_TYPE, nullable=True),
        sa.Column("actor_id", sa.BIGINT(), nullable=True),
        sa.Column(
            "actor_type",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'system'"),
        ),
        sa.Column("trace_id", sa.String(length=64), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            "attempts", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("next_attempt_at", sa.DateTime(), nullable=False),
        sa.Column("locked_by", sa.String(length=100), nullable=True),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(length=2000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sys_event_outbox_id", TABLE, ["id"], unique=False)
    op.create_index(
        "ix_sys_event_outbox_event_type", TABLE, ["event_type"], unique=False
    )
    op.create_index("ix_sys_event_outbox_entity", TABLE, ["entity"], unique=False)
    op.create_index(
        "ix_sys_event_outbox_next_attempt_at",
        TABLE,
        ["next_attempt_at"],
        unique=False,
    )
    op.create_index(
        "ix_sys_event_outbox_due", TABLE, ["status", "next_attempt_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_sys_event_outbox_due", table_name=TABLE)
    op.drop_index("ix_sys_event_outbox_next_attempt_at", table_name=TABLE)
    op.drop_index("ix_sys_event_outbox_entity", table_name=TABLE)
    op.drop_index("ix_sys_event_outbox_event_type", table_name=TABLE)
    op.drop_index("ix_sys_event_outbox_id", table_name=TABLE)
    op.drop_table(TABLE)
