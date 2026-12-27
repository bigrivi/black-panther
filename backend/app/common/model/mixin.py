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
    #: Set by ``OwnedMixin``; CRUD services scope rows only for opted-in models.
    __data_scope__: ClassVar[bool] = False
    #: Column holding the owner for the ``SELF`` scope.
    __data_scope_owner_field__: ClassVar[str] = "created_by"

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


class OwnedMixin(SQLModel):
    """Ownership columns that switch row level data scope on (P4-7).

    ``created_by`` answers "mine" for the ``SELF`` scope. ``department_id``
    records the creator's department at creation time, so moving the user to
    another department later does not move historical rows with them.
    """

    __data_scope__: ClassVar[bool] = True

    created_by: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="user.id", index=True
    )
    department_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="department.id", index=True
    )
