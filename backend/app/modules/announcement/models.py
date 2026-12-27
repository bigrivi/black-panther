"""Broadcast announcements (RuoYi-style notices, follow-up to P5-6)."""

from datetime import datetime

from sqlalchemy import Column, Text, UniqueConstraint
from sqlmodel import BIGINT, SQLModel

from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.model.types import BoolDefault, JSON_TYPE
from app.common.value_types import ValueType


class AnnouncementBase(SQLModel):
    title: str = Field(value_type=ValueType.text, title="title")
    body: str = Field(
        value_type=ValueType.textarea,
        title="body",
        sa_column=Column(Text, nullable=False),
    )
    pinned: bool | None = Field(
        default=False, sa_column_kwargs={"server_default": BoolDefault(False)}
    )
    #: ``all`` | ``department`` | ``users``; scope_ids holds department or user ids.
    scope_type: str = Field(default="all", value_type=ValueType.text, title="scope")
    scope_ids: list[int] = Field(
        default_factory=list, sa_column=Column(JSON_TYPE, nullable=False)
    )


class Announcement(AnnouncementBase, BaseMixin, table=True):
    __tablename__ = "sys_announcement"

    publisher_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="user.id", index=True
    )


class AnnouncementPublic(AnnouncementBase):
    id: int | None
    publisher_id: int | None = None
    created_at: datetime | None = None
    read: bool = False


class AnnouncementCreate(AnnouncementBase):
    pass


class AnnouncementUpdate(SQLModel):
    title: str | None = None
    body: str | None = None
    pinned: bool | None = None
    scope_type: str | None = None
    scope_ids: list[int] | None = None


class AnnouncementRead(BaseMixin, table=True):
    """One row per user who opened an announcement."""

    __tablename__ = "sys_announcement_read"
    __table_args__ = (
        UniqueConstraint("announcement_id", "user_id", name="uq_announcement_read"),
    )

    announcement_id: int = Field(
        sa_type=BIGINT, foreign_key="sys_announcement.id", index=True
    )
    user_id: int = Field(sa_type=BIGINT, foreign_key="user.id", index=True)
    read_at: datetime | None = Field(default=None)
