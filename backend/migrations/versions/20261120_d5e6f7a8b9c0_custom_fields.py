"""runtime custom field definitions

Revision ID: d5e6f7a8b9c0
Revises: b2c3d4e5f6a7
Create Date: 2026-11-20 13:30:00.000000

CF-1: ``custom_field_def`` holds one row per administrator-defined field, the
entity state table carries the definition version used to invalidate caches,
and the first open entity (``toy``) gains the nullable ``custom_data`` JSON
column. No business data is touched.
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

from app.common.model.types import BoolDefault, JSON_TYPE

revision: str = "d5e6f7a8b9c0"
down_revision: str | None = "b2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CUSTOM_FIELD_DEF = "custom_field_def"
CUSTOM_FIELD_ENTITY_STATE = "custom_field_entity_state"
TOY = "toy"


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
        CUSTOM_FIELD_DEF,
        *_mixin_columns(),
        sa.Column("entity", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("label", JSON_TYPE, nullable=False),
        sa.Column("type", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("required", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("default_value", JSON_TYPE, nullable=True),
        sa.Column("options", JSON_TYPE, nullable=True),
        sa.Column("config", JSON_TYPE, nullable=True),
        sa.Column(
            "show_in_list", sa.Boolean(), server_default=sa.true(), nullable=False
        ),
        sa.Column(
            "filterable", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("sortable", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "searchable", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
        sa.Column("sensitive", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("read_roles", JSON_TYPE, nullable=False),
        sa.Column("write_roles", JSON_TYPE, nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity", "key", name="uq_custom_field_def_entity_key"),
    )
    op.create_index(op.f("ix_custom_field_def_id"), CUSTOM_FIELD_DEF, ["id"])
    op.create_index(op.f("ix_custom_field_def_entity"), CUSTOM_FIELD_DEF, ["entity"])
    op.create_index(
        "ix_custom_field_def_entity_status_sort",
        CUSTOM_FIELD_DEF,
        ["entity", "status", "sort_order"],
    )

    op.create_table(
        CUSTOM_FIELD_ENTITY_STATE,
        sa.Column("entity", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("entity"),
    )

    op.add_column(TOY, sa.Column("custom_data", JSON_TYPE, nullable=True))


def downgrade() -> None:
    op.drop_column(TOY, "custom_data")
    op.drop_table(CUSTOM_FIELD_ENTITY_STATE)
    op.drop_index("ix_custom_field_def_entity_status_sort", table_name=CUSTOM_FIELD_DEF)
    op.drop_index(op.f("ix_custom_field_def_entity"), table_name=CUSTOM_FIELD_DEF)
    op.drop_index(op.f("ix_custom_field_def_id"), table_name=CUSTOM_FIELD_DEF)
    op.drop_table(CUSTOM_FIELD_DEF)
