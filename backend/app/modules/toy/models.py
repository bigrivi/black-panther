from datetime import datetime
from typing import Any, ClassVar

from sqlmodel import BIGINT, Relationship, SQLModel

from app.common.model import BaseMixin, CustomFieldsMixin, OwnedMixin
from app.common.model.field import Field
from app.common.model.helper import partial_model
from app.common.value_types import ValueType
from app.enums import IntNameEnum
from app.modules.department.models import Department, DepartmentPublic
from app.modules.position.models import Position, PositionPublic
from app.modules.role.models import Role, RolePublicWithoutActions

from .detail.models import ToyDetail, ToyDetailCreate, ToyDetailPublic


class ToyRoleLink(SQLModel, table=True):
    __tablename__ = "toy_role_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    toy_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="toy.id")
    role_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="role.id")


class Select1Enum(IntNameEnum):
    option1 = 1, "option1"
    option2 = 2, "option2"
    option3 = 3, "option3"


class ToyBase(SQLModel):
    text1: str = Field(
        value_type=ValueType.text, title="text1", description="description"
    )
    text2: str = Field(default=None, value_type=ValueType.text, title="text2")
    textarea1: str | None = Field(
        default=None, value_type=ValueType.textarea, title="textarea1"
    )
    switch1: bool | None = Field(
        default=True,
        value_type=ValueType.switch,
        title="switch1",
        description="description",
    )
    checkbox1: bool | None = Field(
        default=True,
        value_type=ValueType.checkbox,
        title="checkbox1",
        description="description",
    )
    select1: Select1Enum | None = Field(
        enum=Select1Enum,
        default=Select1Enum.option1,
        value_type=ValueType.select,
        title="select1",
        description="select1_description",
    )
    department_id: int | None = Field(
        default=None,
        title="department",
        value_type=ValueType.referenceNode,
        sa_type=BIGINT,
        reference="department",
        hide_in_list=True,
        foreign_key="department.id",
        description="department_description",
    )
    position_id: int = Field(
        foreign_key="position.id",
        title="position",
        value_type=ValueType.reference,
        sa_type=BIGINT,
        reference="position",
        hide_in_list=True,
        priority=10,
    )


class Toy(ToyBase, CustomFieldsMixin, OwnedMixin, BaseMixin, table=True):
    __custom_fields_entity__: ClassVar[str] = "toy"

    department: Department | None = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )
    position: Position | None = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )
    details: list[ToyDetail] = Relationship(
        sa_relationship_kwargs={
            "uselist": True,
            "cascade": "all, delete-orphan",
            "lazy": "noload",
        }
    )
    roles: list["Role"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"}, link_model=ToyRoleLink
    )


class ToyPublic(ToyBase):
    id: int | None
    department: DepartmentPublic | None = Field(
        title="department",
        value_type=ValueType.referenceNode,
        reference="department",
        search_key="department_id",
    )
    position: PositionPublic | None = Field(
        title="position",
        value_type=ValueType.reference,
        reference="position",
        search_key="position_id",
        priority=10,
    )
    created_at: datetime | None = None
    details: list[ToyDetailPublic] = None
    roles: list[RolePublicWithoutActions] = Field(
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9,
    )
    custom_data: dict[str, Any] | None = None


class ToyCreate(ToyBase):
    roles: list[int] | None = Field(
        default=None,
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9,
    )
    details: list[ToyDetailCreate] = Field(
        title="details",
        value_type=ValueType.listTable,
        description="detail description",
    )
    custom_data: dict[str, Any] | None = None


@partial_model
class ToyUpdate(ToyBase):
    roles: list[int] | None = Field(
        default=None,
        title="roles",
        value_type=ValueType.referenceArray,
        reference="role",
        priority=9,
    )
    details: list[ToyDetailCreate] = None
    custom_data: dict[str, Any] | None = None
