from datetime import datetime
from typing import TYPE_CHECKING

from sqlmodel import BIGINT, Field, Relationship, SQLModel

from app.common.model import BaseMixin

if TYPE_CHECKING:
    from app.modules.resource.models import Resource


class ActionBase(SQLModel):
    name: str


class Action(ActionBase, BaseMixin, table=True):
    resource_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="resource.id"
    )
    resource: "Resource" = Relationship(
        sa_relationship_kwargs={"uselist": False, "viewonly": True, "lazy": "noload"}
    )


class ActionPublic(ActionBase):
    id: int | None
    resource_id: int
    valid_state: bool | None
    created_at: datetime | None = None


class ActionCreate(ActionBase):
    pass


class ActionUpdate(ActionBase):
    pass
