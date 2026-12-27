"""Field-level change history.

One row per changed record, written in the same transaction as the change
itself. See ``collector`` for how the rows are captured.
"""

from datetime import datetime

from sqlalchemy import Index, func
from sqlmodel import BIGINT, Column, DateTime, Field, SQLModel

from app.common.model.types import JSON_TYPE

from .enums import ActorType


class AuditLogBase(SQLModel):
    trace_id: str | None = Field(
        default=None, description="Request id, so a row links back to the log page"
    )
    entity: str = Field(description="Table name of the changed record")
    entity_id: int | None = Field(
        default=None, sa_type=BIGINT, description="Primary key of the changed record"
    )
    action: str = Field(description="create / update / delete")
    actor_id: int | None = Field(default=None, sa_type=BIGINT)
    # Snapshotted: users get renamed and deleted, and the trail must stay readable.
    actor_name: str | None = Field(default=None)
    actor_type: str = Field(
        default=ActorType.HUMAN, description="human / agent / system"
    )
    token_name: str | None = Field(
        default=None, description="Personal access token name when actor is an agent"
    )
    changes: list[dict] | None = Field(
        default_factory=list,
        sa_column=Column(
            JSON_TYPE,
            comment="[{field, old, new}]; sensitive values are masked",
        ),
    )


class AuditLog(AuditLogBase, table=True):
    """Append-only: no ``valid_state`` / ``expiry_at``, so nothing hides a row."""

    __tablename__ = "sys_audit_log"
    __table_args__ = (Index("ix_sys_audit_log_entity", "entity", "entity_id"),)

    id: int = Field(sa_type=BIGINT, primary_key=True, index=True, nullable=False)
    created_at: datetime = Field(
        sa_type=DateTime,
        default_factory=datetime.now,
        sa_column_kwargs={"server_default": func.now()},
        nullable=False,
        index=True,
    )


class AuditLogPublic(AuditLogBase):
    id: int
    created_at: datetime | None = None
