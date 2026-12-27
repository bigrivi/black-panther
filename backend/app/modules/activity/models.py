"""Record activity: comments with one reply level (P5-7)."""

from datetime import datetime
from typing import ClassVar

from sqlalchemy import Index, Text, UniqueConstraint
from sqlmodel import BIGINT, Column, DateTime, Field, SQLModel

from app.common.model import BaseMixin
from app.common.model.types import JSON_TYPE


class RecordCommentBase(SQLModel):
    entity: str = Field(max_length=100)
    entity_id: int = Field(sa_type=BIGINT)
    parent_id: int | None = Field(default=None, sa_type=BIGINT)
    author_id: int = Field(sa_type=BIGINT)
    body: str = Field(sa_column=Column(Text))
    mentions: list[int] = Field(default_factory=list, sa_column=Column(JSON_TYPE))
    edited_at: datetime | None = Field(default=None, sa_type=DateTime)


class RecordComment(RecordCommentBase, BaseMixin, table=True):
    __tablename__ = "record_comment"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        Index("ix_record_comment_entity", "entity", "entity_id", "created_at"),
    )


class RecordCommentAttachment(SQLModel, table=True):
    __tablename__ = "record_comment_attachment"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        UniqueConstraint(
            "comment_id", "attachment_id", name="uq_record_comment_attachment"
        ),
    )
    id: int | None = Field(default=None, sa_type=BIGINT, primary_key=True)
    comment_id: int = Field(sa_type=BIGINT, foreign_key="record_comment.id")
    attachment_id: int = Field(sa_type=BIGINT, foreign_key="attachment_file.id")


class CommentCreate(SQLModel):
    body: str
    parent_id: int | None = None
    mentions: list[int] = Field(default_factory=list)
    attachment_ids: list[int] = Field(default_factory=list)


class CommentUpdate(SQLModel):
    body: str


__all__ = [
    "CommentCreate",
    "CommentUpdate",
    "RecordComment",
    "RecordCommentAttachment",
]
