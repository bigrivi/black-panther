from sqlmodel import SQLModel

from app.common.model.field import ValueType


class FieldOptionModel(SQLModel):
    label: str
    value: str | int


class FieldSchemaModel(SQLModel):
    name: str
    label: str
    required: bool | None = False
    value_type: ValueType
    description: str | None = None
    options: list[FieldOptionModel] | None = None
