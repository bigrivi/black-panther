from sqlmodel import BIGINT, SQLModel

from app.common.model import BaseMixin
from app.common.model.field import Field
from app.common.value_types import ValueType
from app.enums import IntNameEnum


class Select2Enum(IntNameEnum):
    option1 = 1, "option10"
    option2 = 2, "option20"
    option3 = 3, "option30"


class ToyDetailBase(SQLModel):
    text1: str = Field(
        value_type=ValueType.text, title="text1", description="description1"
    )
    text2: str = Field(default=None, value_type=ValueType.text, title="text2")

    switch1: bool | None = Field(
        default=True, value_type=ValueType.switch, title="switch1"
    )
    checkbox1: bool | None = Field(
        default=True, value_type=ValueType.checkbox, title="checkbox1"
    )
    select1: Select2Enum | None = Field(
        enum=Select2Enum, default=None, value_type=ValueType.select, title="select1"
    )


class ToyDetail(ToyDetailBase, BaseMixin, table=True):
    __tablename__ = "toy_detail"
    toy_id: int | None = Field(default=None, sa_type=BIGINT, foreign_key="toy.id")


class ToyDetailPublic(ToyDetailBase):
    id: int | None


class ToyDetailCreate(ToyDetailBase):
    pass


class ToyDetailUpdate(ToyDetailBase):
    pass
