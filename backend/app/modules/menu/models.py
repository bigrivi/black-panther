"""Database-driven sidebar menu tree (RuoYi-style sys_menu)."""

from datetime import datetime

from sqlmodel import BIGINT, SQLModel

from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.value_types import ValueType


class MenuBase(SQLModel):
    name: str = Field(unique=True, index=True, value_type=ValueType.text, title="name")
    #: i18n key resolved on the frontend (e.g. ``menus.system.user``).
    label_key: str = Field(value_type=ValueType.text, title="label key")
    #: Frontend icon registry name (e.g. ``Person``); empty = default icon.
    icon: str | None = Field(default=None, value_type=ValueType.text, title="icon")
    path: str | None = Field(default=None, value_type=ValueType.text, title="path")
    sort: int = Field(default=0, value_type=ValueType.number, title="sort")
    visible: bool = Field(default=True, value_type=ValueType.switch, title="visible")
    #: Resource whose ``list`` permission gates visibility; empty = always.
    resource_key: str | None = Field(
        default=None, value_type=ValueType.text, title="resource"
    )
    parent_id: int | None = Field(
        default=None,
        sa_type=BIGINT,
        foreign_key="sys_menu.id",
        index=True,
        value_type=ValueType.reference,
        reference="menu",
        title="parent",
    )


class Menu(MenuBase, BaseMixin, table=True):
    __tablename__ = "sys_menu"


class MenuPublic(MenuBase):
    id: int | None
    created_at: datetime | None = None


class MenuCreate(MenuBase):
    pass


class MenuUpdate(SQLModel):
    name: str | None = None
    label_key: str | None = None
    icon: str | None = None
    path: str | None = None
    sort: int | None = None
    visible: bool | None = None
    resource_key: str | None = None
    parent_id: int | None = None
