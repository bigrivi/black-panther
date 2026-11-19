"""user profile fields: phone and avatar

Revision ID: a3c9f1d2b7e4
Revises: dbf02553e950
Create Date: 2026-11-19 11:05:00.000000

P4-2 lets a user maintain their own profile, which needs a phone number and an
avatar image stored in ``attachment_file``.
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision: str = "a3c9f1d2b7e4"
down_revision: str | None = "b7d1e4c8a2f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK_NAME = "fk_user_avatar_id"


def upgrade() -> None:
    op.add_column(
        "user", sa.Column("phone", sqlmodel.sql.sqltypes.AutoString(), nullable=True)
    )
    op.add_column("user", sa.Column("avatar_id", sa.BIGINT(), nullable=True))
    op.create_foreign_key(FK_NAME, "user", "attachment_file", ["avatar_id"], ["id"])


def downgrade() -> None:
    op.drop_constraint(FK_NAME, "user", type_="foreignkey")
    op.drop_column("user", "avatar_id")
    op.drop_column("user", "phone")
