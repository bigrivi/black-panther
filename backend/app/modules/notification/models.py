"""Notification centre models (P5-6)."""

from datetime import datetime
from typing import ClassVar

from sqlalchemy import Index, Text, UniqueConstraint, func
from sqlmodel import BIGINT, Column, DateTime, Field, SQLModel

from app.common.model.types import JSON_TYPE
from app.utils.datetime import now

LEVEL_INFO = "info"
LEVEL_WARNING = "warning"
LEVEL_ERROR = "error"

CHANNEL_INAPP = "inapp"


class NotificationBase(SQLModel):
    user_id: int = Field(sa_type=BIGINT, index=True)
    type: str = Field(index=True, max_length=100)
    level: str = Field(default=LEVEL_INFO, max_length=20)
    title: str = Field(max_length=200)
    body: str = Field(default="", sa_column=Column(Text))
    link: str | None = Field(default=None, max_length=500)
    entity: str | None = Field(default=None, max_length=100)
    entity_id: int | None = Field(default=None, sa_type=BIGINT)
    read_at: datetime | None = Field(default=None, sa_type=DateTime)
    created_at: datetime = Field(
        default_factory=now,
        sa_type=DateTime,
        sa_column_kwargs={"server_default": func.now()},
    )


class Notification(NotificationBase, table=True):
    __tablename__ = "notification"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        Index("ix_notification_user_unread", "user_id", "read_at", "created_at"),
    )
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationTemplateBase(SQLModel):
    key: str = Field(max_length=100)
    locale: str = Field(default="en", max_length=10)
    channel: str = Field(default=CHANNEL_INAPP, max_length=20)
    subject: str = Field(max_length=200)
    body: str = Field(default="", sa_column=Column(Text))


class NotificationTemplate(NotificationTemplateBase, table=True):
    __tablename__ = "notification_template"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        UniqueConstraint(
            "key", "locale", "channel", name="uq_notification_template_key"
        ),
    )
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationRuleBase(SQLModel):
    name: str = Field(max_length=100)
    event_type: str = Field(max_length=100)
    entity: str | None = Field(default=None, max_length=100)
    condition: dict | None = Field(default=None, sa_column=Column(JSON_TYPE))
    recipients: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    template_key: str = Field(max_length=100)
    channels: list[str] = Field(default_factory=list, sa_column=Column(JSON_TYPE))
    mandatory: bool = Field(default=False)
    enabled: bool = Field(default=True)


class NotificationRule(NotificationRuleBase, table=True):
    __tablename__ = "notification_rule"
    __audit_exclude__: ClassVar[bool] = True
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationPreferenceBase(SQLModel):
    user_id: int = Field(sa_type=BIGINT, index=True)
    event_type: str = Field(max_length=100)
    channel: str = Field(default=CHANNEL_INAPP, max_length=20)
    enabled: bool = Field(default=True)


class NotificationPreference(NotificationPreferenceBase, table=True):
    __tablename__ = "notification_preference"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        UniqueConstraint(
            "user_id", "event_type", "channel", name="uq_notification_preference"
        ),
    )
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationDeliveryBase(SQLModel):
    event_id: int = Field(sa_type=BIGINT)
    rule_id: int = Field(sa_type=BIGINT)
    user_id: int = Field(sa_type=BIGINT)
    channel: str = Field(max_length=20)
    status: str = Field(default="sent", max_length=20)
    attempts: int = Field(default=0)
    last_error: str | None = Field(default=None, sa_column=Column(Text))


class NotificationDelivery(NotificationDeliveryBase, table=True):
    __tablename__ = "notification_delivery"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "rule_id",
            "user_id",
            "channel",
            name="uq_notification_delivery",
        ),
    )
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationPublic(NotificationBase):
    id: int


class NotificationUnread(SQLModel):
    unread: int


class PreferenceItem(SQLModel):
    event_type: str
    channel: str = CHANNEL_INAPP
    enabled: bool = True


__all__ = [
    "CHANNEL_INAPP",
    "LEVEL_ERROR",
    "LEVEL_INFO",
    "LEVEL_WARNING",
    "Notification",
    "NotificationChannel",
    "NotificationChannelPublic",
    "NotificationDelivery",
    "NotificationPreference",
    "NotificationPublic",
    "NotificationRule",
    "NotificationTemplate",
    "NotificationUnread",
    "PreferenceItem",
]


class NotificationChannelBase(SQLModel):
    type: str = Field(max_length=20)
    name: str = Field(max_length=100)
    config: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    enabled: bool = Field(default=True)


class NotificationChannel(NotificationChannelBase, table=True):
    __tablename__ = "notification_channel"
    __audit_exclude__: ClassVar[bool] = True
    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)


class NotificationChannelPublic(NotificationChannelBase):
    id: int
