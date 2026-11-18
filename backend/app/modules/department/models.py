from datetime import datetime

from sqlmodel import BIGINT, Field, Relationship, SQLModel

from app.common.model import BaseMixin


class DepartmentBase(SQLModel):
    name: str
    sort: int | None = Field(default=0)
    leader: str | None = Field(default=None)
    parent_id: int | None = Field(
        default=None, foreign_key="department.id", sa_type=BIGINT
    )


class Department(DepartmentBase, BaseMixin, table=True):
    path: str | None = Field(default=None, index=True, unique=True)
    parent: "Department" = Relationship(
        sa_relationship_kwargs={
            "uselist": False,
            "remote_side": "Department.id",
            "viewonly": True,
            "lazy": "noload",
        }
    )


class DepartmentPublic(DepartmentBase):
    id: int | None
    path: str
    valid_state: bool | None = Field(default=None)
    children: list["DepartmentPublic"] | None = None
    created_at: datetime | None = None


class DepartmentCreate(DepartmentBase):
    valid_state: bool | None = None


class DepartmentUpdate(DepartmentBase):
    valid_state: bool | None = None
