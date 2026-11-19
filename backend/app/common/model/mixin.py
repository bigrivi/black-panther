from datetime import datetime
from typing import ClassVar

from sqlalchemy.sql import func
from sqlmodel import BIGINT, DateTime, Field, SQLModel

from app.common.model.types import BoolDefault, UpdatedAtDefault


class BaseMixin(SQLModel):
    #: Set ``True`` on a model to keep it out of the audit trail (P4-8).
    __audit_exclude__: ClassVar[bool] = False
    #: Column names the audit trail must not record, e.g. large blobs.
    __audit_exclude_fields__: ClassVar[tuple[str, ...]] = ()

    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    valid_state: bool | None = Field(
        default=True, sa_column_kwargs={"server_default": BoolDefault(True)}
    )
    created_at: datetime | None = Field(
        sa_type=DateTime,
        default_factory=datetime.now,
        sa_column_kwargs={"server_default": func.now()},
        nullable=False,
    )
    updated_at: datetime | None = Field(
        default_factory=datetime.now,
        nullable=True,
        sa_type=DateTime,
        sa_column_kwargs={
            "server_default": UpdatedAtDefault(),
            "onupdate": func.now(),
        },
    )
    expiry_at: datetime | None = Field(default=None, nullable=True)
