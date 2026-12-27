from datetime import datetime

from sqlmodel import Field, Relationship, SQLModel

from app.common.model import BaseMixin

from .action.models import Action, ActionPublic


class ResourceBase(SQLModel):
    name: str
    key: str
    description: str | None = Field(default=None)


class Resource(ResourceBase, BaseMixin, table=True):
    actions: list[Action] = Relationship(
        sa_relationship_kwargs={
            "uselist": True,
            "order_by": "Action.id.asc()",
            "cascade": "all, delete-orphan",
            "primaryjoin": "and_(remote(foreign(Action.resource_id))==Resource.id,or_(remote(foreign(Action.expiry_at)) > func.now(),remote(foreign(Action.expiry_at == None))))",
            "lazy": "noload",
        }
    )


class ResourcePublic(ResourceBase):
    id: int | None
    actions: list[ActionPublic] = None
    valid_state: bool | None
    created_at: datetime | None = None


class ResourceCreate(ResourceBase):
    actions: list[str] = None


class ResourceUpdate(ResourceBase):
    actions: list[str] = None
