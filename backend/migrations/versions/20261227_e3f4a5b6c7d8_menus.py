"""sys_menu table

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
Create Date: 2026-12-27 18:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlmodel.sql.sqltypes import AutoString

revision: str = "e3f4a5b6c7d8"
down_revision: str | None = "d2e3f4a5b6c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sys_menu",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("valid_state", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
        sa.Column("name", AutoString(), nullable=False),
        sa.Column("label_key", AutoString(), nullable=False),
        sa.Column("icon", AutoString(), nullable=True),
        sa.Column("path", AutoString(), nullable=True),
        sa.Column("sort", sa.Integer(), nullable=False),
        sa.Column("visible", sa.Boolean(), nullable=False),
        sa.Column("resource_key", AutoString(), nullable=True),
        sa.Column("parent_id", sa.BIGINT(), nullable=True),
        sa.ForeignKeyConstraint(["parent_id"], ["sys_menu.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_menu_id"), "sys_menu", ["id"], unique=False)
    op.create_index(op.f("ix_sys_menu_name"), "sys_menu", ["name"], unique=True)
    op.create_index(
        op.f("ix_sys_menu_parent_id"), "sys_menu", ["parent_id"], unique=False
    )


def downgrade() -> None:
    op.drop_table("sys_menu")
