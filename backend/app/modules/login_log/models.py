from datetime import datetime
from typing import ClassVar

from sqlmodel import BIGINT, Field, SQLModel

from app.common.model import BaseMixin


class LoginLogBase(SQLModel):
    trace_id: str
    user_name: str | None = None
    user_id: int | None = Field(
        default=None, sa_type=BIGINT, foreign_key="user.id", index=True
    )
    ip: str
    user_agent: str
    os: str | None = None
    browser: str | None = None
    device: str | None = None
    msg: str | None = None
    login_time: datetime = Field(index=True)
    status: int = Field(default=1, index=True)


class LoginLog(LoginLogBase, BaseMixin, table=True):
    __tablename__ = "sys_login_log"
    #: P4-7: scoped by the acting user; the table has no department column.
    __data_scope__: ClassVar[bool] = True
    __data_scope_owner_field__: ClassVar[str] = "user_id"


class LoginLogPublic(LoginLogBase):
    id: int
