"""dashboards and widgets

Revision ID: d1e2f3a4b5c6
Revises: d0e1f2a3b4c5
Create Date: 2026-11-21 21:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "d1e2f3a4b5c6"
down_revision: str | None = "d0e1f2a3b4c5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dashboard",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("valid_state", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("owner_id", sa.BIGINT(), nullable=True),
        sa.Column(
            "is_default", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("layout", JSON_TYPE, nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dashboard_id", "dashboard", ["id"])
    op.create_index("ix_dashboard_owner_id", "dashboard", ["owner_id"])
    op.create_table(
        "dashboard_widget",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("dashboard_id", sa.BIGINT(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("config", JSON_TYPE, nullable=True),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("size", sa.String(length=1), nullable=False),
        sa.ForeignKeyConstraint(["dashboard_id"], ["dashboard.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dashboard_id", "order", name="uq_dashboard_widget_order"),
    )
    op.create_index(
        "ix_dashboard_widget_dashboard_id", "dashboard_widget", ["dashboard_id"]
    )


def downgrade() -> None:
    op.drop_table("dashboard_widget")
    op.drop_index("ix_dashboard_owner_id", table_name="dashboard")
    op.drop_index("ix_dashboard_id", table_name="dashboard")
    op.drop_table("dashboard")
