"""row level data scope

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-20 11:30:00.000000

P4-7: roles carry a data scope (new roles default to SELF); existing roles are
backfilled to ALL so the upgrade does not change what anybody can see, and an
administrator can tighten them one by one. ``toy`` is the reference owned
table: it gains ``created_by`` and keeps its existing ``department_id``.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import TINY_INT

revision: str = "b2c3d4e5f6a7"
down_revision: str | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROLE = "role"
TOY = "toy"
FK_NAME = "fk_toy_created_by"
INDEX_NAME = "ix_toy_created_by"


def upgrade() -> None:
    op.add_column(
        ROLE,
        sa.Column("data_scope", TINY_INT, nullable=False, server_default="4"),
    )
    # Backfill before anything can read the column: ALL keeps current access.
    op.execute(f"UPDATE {ROLE} SET data_scope = 1")
    op.add_column(TOY, sa.Column("created_by", sa.BIGINT(), nullable=True))
    op.create_foreign_key(FK_NAME, TOY, "user", ["created_by"], ["id"])
    op.create_index(INDEX_NAME, TOY, ["created_by"], unique=False)


def downgrade() -> None:
    op.drop_constraint(FK_NAME, TOY, type_="foreignkey")
    op.drop_index(INDEX_NAME, table_name=TOY)
    op.drop_column(TOY, "created_by")
    op.drop_column(ROLE, "data_scope")
