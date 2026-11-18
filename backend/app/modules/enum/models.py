from datetime import datetime

from sqlmodel import Field, Relationship, SQLModel

from app.common.model import BaseMixin

from .item.models import EnumItem, EnumItemCreate, EnumItemPublic, EnumItemUpdate


class EnumBase(SQLModel):
    name: str
    key: str
    description: str | None = Field(default=None)


class Enum(EnumBase, BaseMixin, table=True):
    items: list[EnumItem] = Relationship(
        sa_relationship_kwargs={
            "uselist": True,
            "order_by": "EnumItem.sort.asc()",
            "cascade": "all, delete-orphan",
            "primaryjoin": "and_(remote(foreign(EnumItem.enum_id))==Enum.id,or_(remote(foreign(EnumItem.expiry_at)) > func.now(),remote(foreign(EnumItem.expiry_at == None))))",
            "lazy": "noload",
        }
    )


class EnumPublic(EnumBase):
    id: int | None
    items: list[EnumItemPublic] = None
    valid_state: bool | None
    created_at: datetime | None = None


class EnumCreate(EnumBase):
    items: list[EnumItemCreate] = None
    valid_state: bool | None = None


class EnumUpdate(EnumBase):
    items: list[EnumItemUpdate] = None
    valid_state: bool | None = None
