"""audit log table

Revision ID: c4f7a1e93b58
Revises: a3c9f1d2b7e4
Create Date: 2026-11-19 15:00:00.000000

Field-level change history (P4-8). The table is append-only: no
``valid_state`` / ``expiry_at``, so nothing filters a row out later.
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "c4f7a1e93b58"
down_revision: str | None = "a3c9f1d2b7e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "sys_audit_log"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("trace_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("entity", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("entity_id", sa.BIGINT(), nullable=True),
        sa.Column("action", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("actor_id", sa.BIGINT(), nullable=True),
        sa.Column("actor_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("actor_type", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "changes",
            JSON_TYPE,
            nullable=True,
            comment="[{field, old, new}]; sensitive values are masked",
        ),
        sa.Column("id", sa.BIGINT(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_audit_log_id"), TABLE, ["id"], unique=False)
    op.create_index(
        op.f("ix_sys_audit_log_created_at"), TABLE, ["created_at"], unique=False
    )
    op.create_index(
        "ix_sys_audit_log_entity", TABLE, ["entity", "entity_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_sys_audit_log_entity", table_name=TABLE)
    op.drop_index(op.f("ix_sys_audit_log_created_at"), table_name=TABLE)
    op.drop_index(op.f("ix_sys_audit_log_id"), table_name=TABLE)
    op.drop_table(TABLE)
