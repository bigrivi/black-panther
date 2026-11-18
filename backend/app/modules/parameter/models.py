from datetime import datetime

from sqlalchemy.sql import text
from sqlmodel import Field, SQLModel

from app.common.model import BaseMixin


class ParameterBase(SQLModel):
    name: str
    key: str
    value: str
    description: str | None = Field(default=None)
    is_system: bool | None = Field(
        default=True, sa_column_kwargs={"server_default": text("1")}
    )


class Parameter(ParameterBase, BaseMixin, table=True):
    pass


class ParameterPublic(ParameterBase):
    id: int | None
    created_at: datetime | None = None


class ParameterCreate(ParameterBase):
    pass


class ParameterUpdate(ParameterBase):
    pass
