from datetime import datetime
from typing import ClassVar

from sqlmodel import BIGINT, Column, Field, SQLModel, String

from app.common.model import BaseMixin
from app.common.model.types import JSON_TYPE
from app.enums import IntEnumField

from .enums import OperationType


class OperationLogBase(SQLModel):
    trace_id: str
    user_name: str | None = None
    user_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="user.id", index=True
    )
    actor_type: str = Field(
        default="human", description="Who acted: human / agent / system"
    )
    token_name: str | None = Field(
        default=None, description="Personal access token name when actor is an agent"
    )
    method: str
    title: str | None
    path: str
    ip: str
    user_agent: str
    os: str | None = None
    browser: str | None = None
    device: str | None = None
    operation_desc: str | None = Field(
        default=None,
        sa_column=Column(
            String(255),
            comment="Business description, e.g. 'create user'; distinct from title (endpoint description)",
        ),
    )
    operation_type: OperationType | None = IntEnumField(
        OperationType,
        default=None,
        description="Operation type: 1 create / 2 update / 3 delete / 4 login / 5 logout / 6 export / 99 other",
    )
    target: str | None = Field(
        default=None,
        sa_column=Column(
            String(255),
            comment="Business object identifier; see args for the full payload",
        ),
    )
    args: dict | None = Field(default_factory=dict, sa_column=Column(JSON_TYPE))
    code: str
    msg: str | None = None
    cost_time: float
    operation_time: datetime = Field(index=True)
    status: int = Field(default=1, index=True)


class OperationLog(OperationLogBase, BaseMixin, table=True):
    __tablename__ = "sys_operation_log"
    #: P4-7: scoped by the acting user; the table has no department column.
    __data_scope__: ClassVar[bool] = True
    __data_scope_owner_field__: ClassVar[str] = "user_id"


class OperationLogPublic(OperationLogBase):
    id: int


class OperationLogCreate(OperationLogBase):
    pass
