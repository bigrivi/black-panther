"""P2-2: value type inference and the ``Field`` wrapper."""

from datetime import date, datetime
from decimal import Decimal

import pytest

from app.common.model.field import Field
from app.common.value_types import ValueType, infer_value_type
from app.enums import IntNameEnum

pytestmark = pytest.mark.unit


class SampleEnum(IntNameEnum):
    a = 1, "a"
    b = 2, "b"


@pytest.mark.parametrize(
    ("annotation", "expected"),
    [
        (str, ValueType.text),
        (str | None, ValueType.text),
        (bool, ValueType.switch),
        (bool | None, ValueType.switch),
        (int, ValueType.number),
        (float, ValueType.number),
        (Decimal, ValueType.number),
        (date, ValueType.date),
        (datetime, ValueType.datetime),
        (datetime | None, ValueType.datetime),
        (SampleEnum, ValueType.select),
        (SampleEnum | None, ValueType.select),
        (list[int], None),
        (dict[str, int], None),
    ],
)
def test_infer_value_type(annotation, expected):
    assert infer_value_type(annotation) == expected


def test_field_metadata_lands_in_json_schema_extra():
    field = Field(value_type=ValueType.password, reference="user", priority=3)

    assert field.json_schema_extra == {
        "valueType": "password",
        "reference": "user",
        "priority": 3,
        "exportable": True,
    }


def test_field_accepts_plain_strings_and_keeps_enum_options():
    field = Field(enum=SampleEnum, value_type="select")

    assert field.json_schema_extra["valueType"] == "select"
    assert field.json_schema_extra["options"] == [
        {"label": "a", "value": 1},
        {"label": "b", "value": 2},
    ]


def test_unknown_value_type_fails_at_definition_time():
    with pytest.raises(ValueError):
        Field(value_type="tetx")
