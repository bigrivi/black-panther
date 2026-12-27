from datetime import datetime

from sqlalchemy import ForeignKey
from sqlmodel import BIGINT, Column, DateTime, Field, Relationship, SQLModel

from app.common.model import BaseMixin
from app.common.model.field import Field as MetaField
from app.config.settings import settings
from app.modules.department.models import Department, DepartmentPublic
from app.modules.enum.item.models import EnumItem, EnumItemPublic
from app.modules.position.models import Position, PositionPublic
from app.modules.role.models import Role, RolePublic, RolePublicWithoutActions
from app.utils.common import find


class UserRoleLink(SQLModel, table=True):
    __tablename__ = "user_role_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    user_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="user.id")
    role_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="role.id")


class UserPositionLink(SQLModel, table=True):
    __tablename__ = "user_position_link"
    id: int = Field(
        sa_type=BIGINT,
        primary_key=True,
        index=True,
        nullable=False,
    )
    user_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="user.id")
    position_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="position.id"
    )


class UserBase(SQLModel):
    is_active: bool | None = Field(default=True)
    is_superuser: bool | None = Field(default=False)
    login_name: str
    user_name: str
    email: str | None = MetaField(default=None, sensitive=True)
    phone: str | None = MetaField(default=None, sensitive=True)
    # use_alter breaks the user <-> attachment_file cycle, so create_all can
    # still order the tables.
    avatar_id: int | None = Field(
        default=None,
        sa_column=Column(
            BIGINT,
            ForeignKey("attachment_file.id", use_alter=True, name="fk_user_avatar_id"),
            nullable=True,
        ),
    )
    department_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="department.id"
    )
    gender_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="enum_item.id"
    )


class User(UserBase, BaseMixin, table=True):
    password: str
    department: Department = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )
    gender: EnumItem = Relationship(
        sa_relationship_kwargs={"lazy": "noload"},
    )

    positions: list["Position"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"}, link_model=UserPositionLink
    )
    roles: list["Role"] = Relationship(
        sa_relationship_kwargs={"lazy": "noload"}, link_model=UserRoleLink
    )
    role_links: list[UserRoleLink] = Relationship(
        sa_relationship_kwargs={"lazy": "noload", "viewonly": True}
    )

    last_ip: str | None = None
    last_login_date: datetime = Field(
        default=None, sa_column=Column(DateTime, nullable=True)
    )
    num_error_login: int | None = None
    last_error_login: datetime = Field(
        default=None, sa_column=Column(DateTime, nullable=True)
    )
    last_pwd_modify_date: datetime = Field(
        default=None, sa_column=Column(DateTime, nullable=True)
    )

    def exist_role(self, role_code: str):
        return find(self.roles, lambda x: x.code == role_code) is not None


class UserPublic(UserBase):
    id: int
    created_at: datetime | None = None
    roles: list[RolePublic] = None
    department_id: int | None = None
    department: DepartmentPublic | None = None
    positions: list[PositionPublic] = None
    gender: EnumItemPublic | None = None


class CurrentUser(UserBase):
    id: int
    valid_state: bool | None = None
    expiry_at: datetime | None = None
    last_login_date: datetime | None = None
    roles: list[RolePublicWithoutActions] = None
    positions: list[PositionPublic] = None
    permissions: list[str] = None
    department_path: str | None = None


class UserProfile(UserBase):
    """What a user may read and change about their own account."""

    id: int


class UserProfileUpdate(SQLModel):
    """Whitelist of self-service profile fields.

    Everything else (``is_active``, ``is_superuser``, ``roles``, ``positions``,
    ``department_id``, ``valid_state``) is silently dropped by pydantic, so a
    crafted body cannot escalate privileges.
    """

    user_name: str | None = None
    email: str | None = None
    phone: str | None = None
    gender_id: int | None = None
    avatar_id: int | None = None


class UserCreate(UserBase):
    password: str = Field(min_length=settings.PASSWORD_MIN_LENGTH)
    roles: list[int] | None = None
    positions: list[int] | None = None
    department_id: int | None = None


class UserUpdate(UserBase):
    valid_state: bool | None = None
    roles: list[int] | None = None
    positions: list[int] | None = None
    department_id: int | None = None
