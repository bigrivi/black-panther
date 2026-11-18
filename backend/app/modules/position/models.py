from datetime import datetime

from sqlmodel import Field, SQLModel

from app.common.model import BaseMixin


class PositionBase(SQLModel):
    name: str
    code: str
    description: str | None = Field(default=None)


class Position(PositionBase, BaseMixin, table=True):
    pass


class PositionPublic(PositionBase):
    id: int | None
    created_at: datetime | None = None
    valid_state: bool | None = None


class PositionCreate(PositionBase):
    pass


class PositionUpdate(PositionBase):
    valid_state: bool | None = None
