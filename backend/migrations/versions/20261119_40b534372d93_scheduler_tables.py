"""scheduler tables

Revision ID: 40b534372d93
Revises: c4f7a1e93b58
Create Date: 2026-11-19 21:51:21.211064

``sys_job`` mirrors the jobs declared by ``scheduled_job`` decorators and keeps
the administrator's ``enabled`` / cron edits; ``sys_job_log`` records every run.
Both are ordinary SQLModel tables, so they carry the mixin columns.
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

from app.common.model.types import BoolDefault

revision: str = "40b534372d93"
down_revision: str | None = "c4f7a1e93b58"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JOB = "sys_job"
JOB_LOG = "sys_job_log"


def _updated_at_default() -> sa.TextClause:
    """MySQL keeps ``ON UPDATE CURRENT_TIMESTAMP``; every other dialect uses ``now()``."""
    if op.get_context().dialect.name == "mysql":
        return sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
    return sa.func.now()


def _mixin_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.BIGINT(), nullable=False),
        sa.Column(
            "valid_state", sa.Boolean(), server_default=BoolDefault(True), nullable=True
        ),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=_updated_at_default(),
            nullable=True,
        ),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        JOB,
        *_mixin_columns(),
        sa.Column("job_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("trigger_type", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("trigger_args", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "enabled",
            sa.Boolean(),
            server_default=BoolDefault(True),
            nullable=False,
        ),
        sa.Column("last_run_at", sa.DateTime(), nullable=True),
        sa.Column("last_status", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_job_id"), JOB, ["id"], unique=False)
    op.create_index(op.f("ix_sys_job_job_id"), JOB, ["job_id"], unique=True)

    op.create_table(
        JOB_LOG,
        *_mixin_columns(),
        sa.Column("job_id", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("error", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("trace_id", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_job_log_id"), JOB_LOG, ["id"], unique=False)
    op.create_index(op.f("ix_sys_job_log_job_id"), JOB_LOG, ["job_id"], unique=False)
    op.create_index(
        op.f("ix_sys_job_log_started_at"), JOB_LOG, ["started_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_sys_job_log_started_at"), table_name=JOB_LOG)
    op.drop_index(op.f("ix_sys_job_log_job_id"), table_name=JOB_LOG)
    op.drop_index(op.f("ix_sys_job_log_id"), table_name=JOB_LOG)
    op.drop_table(JOB_LOG)
    op.drop_index(op.f("ix_sys_job_job_id"), table_name=JOB)
    op.drop_index(op.f("ix_sys_job_id"), table_name=JOB)
    op.drop_table(JOB)
