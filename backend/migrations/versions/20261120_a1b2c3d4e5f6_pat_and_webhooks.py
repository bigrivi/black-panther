"""personal access tokens and webhooks

Revision ID: a1b2c3d4e5f6
Revises: 40b534372d93
Create Date: 2026-11-20 10:00:00.000000

P4-12: ``api_token`` backs personal access tokens (only the hash is stored),
``webhook`` / ``webhook_delivery`` back outgoing event delivery. The audit and
operation logs gain the actor type and the token name so a request made with a
token is distinguishable from a human using the same account.
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op

from app.common.model.types import BoolDefault, JSON_TYPE

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = "40b534372d93"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

API_TOKEN = "api_token"
WEBHOOK = "webhook"
WEBHOOK_DELIVERY = "webhook_delivery"
AUDIT_LOG = "sys_audit_log"
OPERATION_LOG = "sys_operation_log"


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
    op.add_column(
        AUDIT_LOG,
        sa.Column("token_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    )
    # Existing rows predate tokens; the server default keeps the column valid
    # while the application always writes the value explicitly.
    op.add_column(
        OPERATION_LOG,
        sa.Column(
            "actor_type",
            sqlmodel.sql.sqltypes.AutoString(),
            nullable=False,
            server_default=sa.text("'human'"),
        ),
    )
    op.add_column(
        OPERATION_LOG,
        sa.Column("token_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    )

    op.create_table(
        API_TOKEN,
        *_mixin_columns(),
        sa.Column("user_id", sa.BIGINT(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("prefix", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("token_hash", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_api_token_id"), API_TOKEN, ["id"], unique=False)
    op.create_index(op.f("ix_api_token_user_id"), API_TOKEN, ["user_id"], unique=False)
    op.create_index(op.f("ix_api_token_prefix"), API_TOKEN, ["prefix"], unique=False)
    op.create_index(
        op.f("ix_api_token_token_hash"), API_TOKEN, ["token_hash"], unique=True
    )
    op.create_index(
        op.f("ix_api_token_expires_at"), API_TOKEN, ["expires_at"], unique=False
    )

    op.create_table(
        WEBHOOK,
        *_mixin_columns(),
        sa.Column("url", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("secret", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("events", JSON_TYPE, nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_webhook_id"), WEBHOOK, ["id"], unique=False)

    op.create_table(
        WEBHOOK_DELIVERY,
        sa.Column("id", sa.BIGINT(), nullable=False),
        sa.Column("webhook_id", sa.BIGINT(), nullable=False),
        sa.Column("event", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("error", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["webhook_id"], ["webhook.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_webhook_delivery_id"), WEBHOOK_DELIVERY, ["id"], unique=False
    )
    op.create_index(
        op.f("ix_webhook_delivery_webhook_id"),
        WEBHOOK_DELIVERY,
        ["webhook_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_webhook_delivery_event"), WEBHOOK_DELIVERY, ["event"], unique=False
    )
    op.create_index(
        op.f("ix_webhook_delivery_created_at"),
        WEBHOOK_DELIVERY,
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_webhook_delivery_created_at"), table_name=WEBHOOK_DELIVERY)
    op.drop_index(op.f("ix_webhook_delivery_event"), table_name=WEBHOOK_DELIVERY)
    op.drop_index(op.f("ix_webhook_delivery_webhook_id"), table_name=WEBHOOK_DELIVERY)
    op.drop_index(op.f("ix_webhook_delivery_id"), table_name=WEBHOOK_DELIVERY)
    op.drop_table(WEBHOOK_DELIVERY)

    op.drop_index(op.f("ix_webhook_id"), table_name=WEBHOOK)
    op.drop_table(WEBHOOK)

    op.drop_index(op.f("ix_api_token_expires_at"), table_name=API_TOKEN)
    op.drop_index(op.f("ix_api_token_token_hash"), table_name=API_TOKEN)
    op.drop_index(op.f("ix_api_token_prefix"), table_name=API_TOKEN)
    op.drop_index(op.f("ix_api_token_user_id"), table_name=API_TOKEN)
    op.drop_index(op.f("ix_api_token_id"), table_name=API_TOKEN)
    op.drop_table(API_TOKEN)

    op.drop_column(OPERATION_LOG, "token_name")
    op.drop_column(OPERATION_LOG, "actor_type")
    op.drop_column(AUDIT_LOG, "token_name")
