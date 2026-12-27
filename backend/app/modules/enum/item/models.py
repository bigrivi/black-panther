from datetime import datetime
from typing import TYPE_CHECKING

from sqlmodel import BIGINT, Field, Relationship, SQLModel

from app.common.model import BaseMixin

if TYPE_CHECKING:
    from app.modules.enum.models import Enum


class EnumItemBase(SQLModel):
    name: str
    value: str
    sort: int
    #: Disabled items stay stored but are hidden from dictionary lookups.
    status: bool | None = Field(default=True)
    #: At most one default per enum is enforced by the service layer.
    is_default: bool | None = Field(default=False)
    #: MUI chip color name (default/primary/secondary/error/info/success/warning).
    tag: str | None = Field(default=None)
    description: str | None = Field(default=None)


class EnumItem(EnumItemBase, BaseMixin, table=True):
    __tablename__ = "enum_item"
    enum_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="enum.id")
    enum: "Enum" = Relationship(
        sa_relationship_kwargs={"uselist": False, "viewonly": True, "lazy": "noload"}
    )


class EnumItemPublic(EnumItemBase):
    id: int | None
    valid_state: bool | None = None
    created_at: datetime | None = None


class EnumItemCreate(EnumItemBase):
    valid_state: bool | None = None


class EnumItemUpdate(EnumItemBase):
    valid_state: bool | None = None
