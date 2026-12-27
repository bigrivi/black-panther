"""Database-backed background tasks (P5-2).

A task row is the queue entry, the progress record and the result holder. The
worker claims rows with ``SKIP LOCKED`` and renews a lease while running, so a
crashed process is picked up again after ``locked_until`` expires.
"""

from datetime import datetime
from typing import ClassVar

from sqlalchemy import Index, Text, func
from sqlmodel import BIGINT, Column, DateTime, Field, SQLModel

from app.common.model.types import JSON_TYPE
from app.utils.datetime import now

STATUS_QUEUED = "queued"
STATUS_RUNNING = "running"
STATUS_SUCCEEDED = "succeeded"
STATUS_FAILED = "failed"
STATUS_CANCELED = "canceled"

ACTIVE_STATUSES = (STATUS_QUEUED, STATUS_RUNNING)


class TaskBase(SQLModel):
    type: str = Field(index=True, max_length=100)
    params: dict = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    status: str = Field(default=STATUS_QUEUED, index=True, max_length=20)
    progress: int = Field(default=0)
    message: str | None = Field(default=None, max_length=255)
    result: dict | None = Field(default=None, sa_column=Column(JSON_TYPE))
    error: str | None = Field(default=None, sa_column=Column(Text))
    created_by: int | None = Field(default=None, sa_type=BIGINT, index=True)
    created_at: datetime = Field(
        default_factory=now,
        sa_type=DateTime,
        sa_column_kwargs={"server_default": func.now()},
    )
    started_at: datetime | None = Field(default=None, sa_type=DateTime)
    finished_at: datetime | None = Field(default=None, sa_type=DateTime)
    attempts: int = Field(default=0)
    max_attempts: int = Field(default=1)
    locked_by: str | None = Field(default=None, max_length=100)
    locked_until: datetime | None = Field(default=None, sa_type=DateTime)
    cancel_requested: bool = Field(default=False)


class Task(TaskBase, table=True):
    __tablename__ = "sys_task"
    __audit_exclude__: ClassVar[bool] = True
    __table_args__ = (Index("ix_sys_task_status_created", "status", "created_at"),)

    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )


class TaskPublic(TaskBase):
    id: int


class TaskListPublic(SQLModel):
    items: list[TaskPublic]
    total: int


class TaskCancelPublic(SQLModel):
    id: int
    status: str


__all__ = [
    "ACTIVE_STATUSES",
    "STATUS_CANCELED",
    "STATUS_FAILED",
    "STATUS_QUEUED",
    "STATUS_RUNNING",
    "STATUS_SUCCEEDED",
    "Task",
    "TaskBase",
    "TaskCancelPublic",
    "TaskListPublic",
    "TaskPublic",
]
