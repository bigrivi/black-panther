"""Runtime custom field definitions and per-entity cache versions (CF-1).

``custom_field_def`` stores one row per field an administrator adds to an open
entity; business rows keep their values in the entity's ``custom_data`` JSON
column. ``custom_field_entity_state`` carries the version that invalidates the
definition cache after every change (CF-2/CF-6).
"""

import enum
from datetime import datetime
from typing import Any

from sqlalchemy import Index, UniqueConstraint, false, func, true
from sqlmodel import DateTime, SQLModel
from sqlmodel.sql.sqltypes import AutoString

from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.model.helper import partial_model
from app.common.model.types import JSON_TYPE
from app.common.value_types import ValueType

STATUS_ACTIVE = "active"
STATUS_ARCHIVED = "archived"


class CustomFieldType(str, enum.Enum):
    """Selectable field kinds, stored as plain strings in ``type``."""

    text = "text"
    textarea = "textarea"
    number = "number"
    switch = "switch"
    select = "select"
    multiSelect = "multiSelect"
    date = "date"
    datetime = "datetime"
    upload = "upload"
    richtext = "richtext"
    cascader = "cascader"
    slider = "slider"
    rate = "rate"
    color = "color"
    time = "time"
    daterange = "daterange"
    reference = "reference"
    referenceArray = "referenceArray"


class CustomFieldStatus(str, enum.Enum):
    active = "active"
    archived = "archived"


class CustomFieldDefBase(SQLModel):
    label: dict[str, str] = Field(default_factory=dict, sa_type=JSON_TYPE)
    type: str = Field(
        value_type=ValueType.select,
        enum=CustomFieldType,
        sa_type=AutoString(),
        title="type",
    )
    required: bool = Field(default=False, sa_column_kwargs={"server_default": false()})
    default_value: Any = Field(default=None, sa_type=JSON_TYPE, nullable=True)
    options: list[dict[str, Any]] | None = Field(default=None, sa_type=JSON_TYPE)
    config: dict[str, Any] | None = Field(default=None, sa_type=JSON_TYPE)
    show_in_list: bool = Field(
        default=True, sa_column_kwargs={"server_default": true()}
    )
    filterable: bool = Field(
        default=False, sa_column_kwargs={"server_default": false()}
    )
    sortable: bool = Field(default=False, sa_column_kwargs={"server_default": false()})
    searchable: bool = Field(
        default=False, sa_column_kwargs={"server_default": false()}
    )
    sensitive: bool = Field(default=False, sa_column_kwargs={"server_default": false()})
    read_roles: list[int] = Field(default_factory=list, sa_type=JSON_TYPE)
    write_roles: list[int] = Field(default_factory=list, sa_type=JSON_TYPE)
    sort_order: int = 0
    status: str = Field(
        default=STATUS_ACTIVE,
        value_type=ValueType.select,
        enum=CustomFieldStatus,
        sa_type=AutoString(),
        title="status",
    )


class CustomFieldDef(CustomFieldDefBase, BaseMixin, table=True):
    __tablename__ = "custom_field_def"
    __table_args__ = (
        UniqueConstraint("entity", "key", name="uq_custom_field_def_entity_key"),
        Index(
            "ix_custom_field_def_entity_status_sort",
            "entity",
            "status",
            "sort_order",
        ),
    )

    entity: str = Field(index=True)
    key: str


class CustomFieldEntityState(SQLModel, table=True):
    __tablename__ = "custom_field_entity_state"

    entity: str = Field(primary_key=True)
    version: int = Field(default=1)
    updated_at: datetime = Field(
        default_factory=datetime.now,
        sa_type=DateTime,
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": func.now(),
        },
    )


class CustomFieldDefCreate(CustomFieldDefBase):
    entity: str
    key: str


@partial_model
class CustomFieldDefUpdate(CustomFieldDefBase):
    pass


class CustomFieldDefPublic(CustomFieldDefBase):
    id: int | None = None
    entity: str
    key: str
    created_at: datetime | None = None


__all__ = [
    "STATUS_ACTIVE",
    "STATUS_ARCHIVED",
    "CustomFieldDef",
    "CustomFieldDefCreate",
    "CustomFieldDefPublic",
    "CustomFieldDefUpdate",
    "CustomFieldEntityState",
]
