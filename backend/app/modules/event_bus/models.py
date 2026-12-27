"""Transactional outbox for domain events (P5-1).

Rows are written in the same transaction as the change they describe, so a
rollback removes the event and a commit makes it durable. A background
dispatcher delivers them at least once and records failures here.
"""

from datetime import datetime
from typing import ClassVar

from sqlalchemy import Index, func
from sqlmodel import BIGINT, Column, DateTime, Field, SQLModel

from app.common.model.types import JSON_TYPE
from app.utils.datetime import now

STATUS_PENDING = "pending"
STATUS_PROCESSING = "processing"
STATUS_DONE = "done"
STATUS_FAILED = "failed"


class EventOutboxBase(SQLModel):
    event_type: str = Field(index=True, max_length=100)
    entity: str | None = Field(default=None, index=True, max_length=100)
    entity_id: int | None = Field(default=None, sa_type=BIGINT)
    #: Change names and already-masked values; never a full row.
    payload: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    actor_id: int | None = Field(default=None, sa_type=BIGINT)
    actor_type: str = Field(default="system", max_length=20)
    trace_id: str | None = Field(default=None, max_length=64)
    status: str = Field(default=STATUS_PENDING, max_length=20)
    attempts: int = Field(default=0)
    next_attempt_at: datetime = Field(default_factory=now, sa_type=DateTime, index=True)
    locked_by: str | None = Field(default=None, max_length=100)
    locked_until: datetime | None = Field(default=None, sa_type=DateTime)
    last_error: str | None = Field(default=None, max_length=2000)
    created_at: datetime = Field(
        default_factory=now,
        sa_type=DateTime,
        sa_column_kwargs={"server_default": func.now()},
    )


class EventOutbox(EventOutboxBase, table=True):
    __tablename__ = "sys_event_outbox"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (Index("ix_sys_event_outbox_due", "status", "next_attempt_at"),)

    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )


class EventOutboxPublic(EventOutboxBase):
    id: int
    created_at: datetime | None = None


__all__ = [
    "STATUS_DONE",
    "STATUS_FAILED",
    "STATUS_PENDING",
    "STATUS_PROCESSING",
    "EventOutbox",
    "EventOutboxBase",
    "EventOutboxPublic",
]
