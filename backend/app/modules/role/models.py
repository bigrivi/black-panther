from datetime import datetime

from sqlmodel import Relationship, SQLModel

from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.model.link import RoleActionLink
from app.modules.resource.action.models import Action, ActionPublic

from .enums import DataScope


class RoleBase(SQLModel):
    name: str
    code: str | None = None
    description: str | None = Field(default=None)
    data_scope: DataScope = Field(
        enum=DataScope,
        default=DataScope.SELF,
        title="data_scope",
    )


class Role(RoleBase, BaseMixin, table=True):
    actions: list["Action"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"}, link_model=RoleActionLink
    )


class RolePublic(RoleBase):
    id: int | None
    actions: list[ActionPublic] | None = None
    valid_state: bool | None = None
    created_at: datetime = None


class RolePublicWithoutActions(RoleBase):
    id: int | None
    valid_state: bool | None = None
    created_at: datetime = None
    expiry_at: datetime | None = None


class RoleCreate(RoleBase):
    valid_state: bool | None = None


class RoleUpdate(RoleBase):
    valid_state: bool | None = None
