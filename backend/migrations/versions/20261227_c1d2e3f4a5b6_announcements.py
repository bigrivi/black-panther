"""announcements and read receipts

Revision ID: c1d2e3f4a5b6
Revises: d1e2f3a4b5c6
Create Date: 2026-12-27 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlmodel.sql.sqltypes import AutoString

from app.common.model.types import BoolDefault, JSON_TYPE

revision: str = "c1d2e3f4a5b6"
down_revision: str | None = "d1e2f3a4b5c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sys_announcement",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("valid_state", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
        sa.Column("title", AutoString(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "pinned", sa.Boolean(), nullable=True, server_default=BoolDefault(False)
        ),
        sa.Column("scope_type", AutoString(), nullable=False),
        sa.Column("scope_ids", JSON_TYPE, nullable=False),
        sa.Column("publisher_id", sa.BIGINT(), nullable=True),
        sa.ForeignKeyConstraint(["publisher_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_sys_announcement_id"), "sys_announcement", ["id"], unique=False
    )
    op.create_index(
        op.f("ix_sys_announcement_publisher_id"),
        "sys_announcement",
        ["publisher_id"],
        unique=False,
    )
    op.create_table(
        "sys_announcement_read",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("valid_state", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
        sa.Column("announcement_id", sa.BIGINT(), nullable=False),
        sa.Column("user_id", sa.BIGINT(), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["announcement_id"], ["sys_announcement.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("announcement_id", "user_id", name="uq_announcement_read"),
    )
    op.create_index(
        op.f("ix_sys_announcement_read_id"),
        "sys_announcement_read",
        ["id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sys_announcement_read_announcement_id"),
        "sys_announcement_read",
        ["announcement_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_sys_announcement_read_user_id"),
        "sys_announcement_read",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("sys_announcement_read")
    op.drop_table("sys_announcement")
