"""notification centre

Revision ID: b8c9d0e1f2a3
Revises: f7a8b9c0d1e2
Create Date: 2026-11-21 20:10:00.000000

P5-6 core: in-app notifications, templates, rules, preferences and a delivery
ledger used to keep at-least-once event delivery idempotent.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "b8c9d0e1f2a3"
down_revision: str | None = "f7a8b9c0d1e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notification",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BIGINT(), nullable=False),
        sa.Column("type", sa.String(length=100), nullable=False),
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("link", sa.String(length=500), nullable=True),
        sa.Column("entity", sa.String(length=100), nullable=True),
        sa.Column("entity_id", sa.BIGINT(), nullable=True),
        sa.Column("read_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_id", "notification", ["id"])
    op.create_index("ix_notification_user_id", "notification", ["user_id"])
    op.create_index("ix_notification_type", "notification", ["type"])
    op.create_index(
        "ix_notification_user_unread",
        "notification",
        ["user_id", "read_at", "created_at"],
    )

    op.create_table(
        "notification_template",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "key", "locale", "channel", name="uq_notification_template_key"
        ),
    )
    op.create_index("ix_notification_template_id", "notification_template", ["id"])

    op.create_table(
        "notification_rule",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("entity", sa.String(length=100), nullable=True),
        sa.Column("condition", JSON_TYPE, nullable=True),
        sa.Column("recipients", JSON_TYPE, nullable=True),
        sa.Column("template_key", sa.String(length=100), nullable=False),
        sa.Column("channels", JSON_TYPE, nullable=True),
        sa.Column("mandatory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_notification_rule_id", "notification_rule", ["id"])

    op.create_table(
        "notification_preference",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BIGINT(), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id", "event_type", "channel", name="uq_notification_preference"
        ),
    )
    op.create_index("ix_notification_preference_id", "notification_preference", ["id"])
    op.create_index(
        "ix_notification_preference_user_id", "notification_preference", ["user_id"]
    )

    op.create_table(
        "notification_delivery",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.BIGINT(), nullable=False),
        sa.Column("rule_id", sa.BIGINT(), nullable=False),
        sa.Column("user_id", sa.BIGINT(), nullable=False),
        sa.Column("channel", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "attempts", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id",
            "rule_id",
            "user_id",
            "channel",
            name="uq_notification_delivery",
        ),
    )
    op.create_index("ix_notification_delivery_id", "notification_delivery", ["id"])


def downgrade() -> None:
    op.drop_table("notification_delivery")
    op.drop_table("notification_preference")
    op.drop_table("notification_rule")
    op.drop_table("notification_template")
    op.drop_table("notification")
