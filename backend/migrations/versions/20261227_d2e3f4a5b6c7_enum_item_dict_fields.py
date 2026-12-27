"""enum item dictionary fields: status, is_default, tag

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-12-27 12:05:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlmodel.sql.sqltypes import AutoString

from app.common.model.types import BoolDefault

revision: str = "d2e3f4a5b6c7"
down_revision: str | None = "c1d2e3f4a5b6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "enum_item",
        sa.Column(
            "status", sa.Boolean(), nullable=True, server_default=BoolDefault(True)
        ),
    )
    op.add_column(
        "enum_item",
        sa.Column(
            "is_default", sa.Boolean(), nullable=True, server_default=BoolDefault(False)
        ),
    )
    op.add_column("enum_item", sa.Column("tag", AutoString(), nullable=True))


def downgrade() -> None:
    op.drop_column("enum_item", "tag")
    op.drop_column("enum_item", "is_default")
    op.drop_column("enum_item", "status")
