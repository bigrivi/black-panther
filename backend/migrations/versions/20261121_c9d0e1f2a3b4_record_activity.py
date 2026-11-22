"""record comments and attachments

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-11-21 20:40:00.000000

P5-7: one-level comment threads per record plus their attachment links.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.common.model.types import JSON_TYPE

revision: str = "c9d0e1f2a3b4"
down_revision: str | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "record_comment",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("valid_state", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("expiry_at", sa.DateTime(), nullable=True),
        sa.Column("entity", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.BIGINT(), nullable=False),
        sa.Column("parent_id", sa.BIGINT(), nullable=True),
        sa.Column("author_id", sa.BIGINT(), nullable=False),
        sa.Column("body", sa.Text(), nullable=True),
        sa.Column("mentions", JSON_TYPE, nullable=True),
        sa.Column("edited_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_record_comment_entity",
        "record_comment",
        ["entity", "entity_id", "created_at"],
    )
    op.create_index("ix_record_comment_id", "record_comment", ["id"])

    op.create_table(
        "record_comment_attachment",
        sa.Column("id", sa.BIGINT(), autoincrement=True, nullable=False),
        sa.Column("comment_id", sa.BIGINT(), nullable=False),
        sa.Column("attachment_id", sa.BIGINT(), nullable=False),
        sa.ForeignKeyConstraint(["comment_id"], ["record_comment.id"]),
        sa.ForeignKeyConstraint(["attachment_id"], ["attachment_file.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "comment_id", "attachment_id", name="uq_record_comment_attachment"
        ),
    )


def downgrade() -> None:
    op.drop_table("record_comment_attachment")
    op.drop_index("ix_record_comment_entity", table_name="record_comment")
    op.drop_index("ix_record_comment_id", table_name="record_comment")
    op.drop_table("record_comment")
