"""CF-2: definition and single-value rules, no database needed."""

from types import SimpleNamespace

import pytest

from app.modules.custom_field.models import (
    CustomFieldDef,
    CustomFieldDefCreate,
    CustomFieldDefUpdate,
)
from app.modules.custom_field.schema import (
    ARCHIVED,
    INVALID_OPTION,
    INVALID_TYPE,
    OUT_OF_RANGE,
    SCHEMA_CHANGED,
    CustomFieldError,
    FieldLike,
    validate_definition,
    validate_value,
)

pytestmark = pytest.mark.unit


def _create(**overrides) -> CustomFieldDefCreate:
    payload = {
        "entity": "toy",
        "key": "color",
        "type": "text",
        "label": {"en": "Color"},
    }
    payload.update(overrides)
    return CustomFieldDefCreate(**payload)


def _stored(**overrides) -> CustomFieldDef:
    payload = {
        "entity": "toy",
        "key": "color",
        "type": "text",
        "label": {"en": "Color"},
        "config": {},
        "options": None,
    }
    payload.update(overrides)
    return CustomFieldDef(**payload)


def _field(**overrides) -> FieldLike:
    payload = {"key": "color", "type": "text", "config": {}, "options": None}
    payload.update(overrides)
    return FieldLike(**payload)


def _options(*values: str) -> list[dict]:
    return [
        {"value": value, "label": {"en": value.title()}, "archived": False}
        for value in values
    ]


@pytest.mark.parametrize("key", ["color", "due_date", "priority2", "a1"])
def test_valid_keys_pass(key: str):
    assert validate_definition(_create(key=key))["key"] == key


@pytest.mark.parametrize(
    "key",
    ["Color", "1color", "a", "_color", "a" * 41, "id", "custom_data", "__proto__"],
)
def test_bad_keys_are_rejected(key: str):
    with pytest.raises(CustomFieldError) as caught:
        validate_definition(_create(key=key))
    assert caught.value.code == INVALID_TYPE


@pytest.mark.parametrize(
    "label",
    [
        {"zh": "颜色"},
        {"en": ""},
        {"en": "x" * 101},
        {"en": "Color", "fr": "Couleur"},
        {},
    ],
)
def test_bad_labels_are_rejected(label: dict):
    with pytest.raises(CustomFieldError) as caught:
        validate_definition(_create(label=label))
    assert caught.value.code in (INVALID_TYPE, OUT_OF_RANGE)


def test_config_is_type_specific_and_rejects_free_regex():
    valid = validate_definition(_create(config={"max_length": 20, "format": "email"}))
    assert valid["config"] == {"max_length": 20, "format": "email"}

    with pytest.raises(CustomFieldError):
        validate_definition(_create(config={"pattern": "^a+$"}))
    with pytest.raises(CustomFieldError):
        validate_definition(_create(type="number", config={"min": 5, "max": 1}))
    with pytest.raises(CustomFieldError):
        validate_definition(_create(type="textarea", config={"format": "email"}))


@pytest.mark.parametrize(
    "options",
    [
        [{"value": "high", "label": {"en": "High"}}],
        [],
    ],
)
def test_valid_options_pass(options: list[dict]):
    assert validate_definition(_create(type="select", options=options))["options"] == [
        {**option, "archived": option.get("archived", False)} for option in options
    ]


@pytest.mark.parametrize(
    "options",
    [
        [{"value": "High", "label": {"en": "High"}}],
        [
            {"value": "high", "label": {"en": "High"}},
            {"value": "high", "label": {"en": "Again"}},
        ],
        [{"value": "high", "label": {}}],
    ],
)
def test_bad_options_are_rejected(options: list[dict]):
    with pytest.raises(CustomFieldError):
        validate_definition(_create(type="select", options=options))


def test_options_are_not_allowed_on_text():
    with pytest.raises(CustomFieldError):
        validate_definition(_create(options=_options("high")))


def test_option_limit_is_enforced():
    options = _options(*(f"v{index}" for index in range(201)))
    with pytest.raises(CustomFieldError) as caught:
        validate_definition(_create(type="select", options=options))
    assert caught.value.code == OUT_OF_RANGE


def test_default_value_must_match_the_type():
    with pytest.raises(CustomFieldError):
        validate_definition(_create(type="number", default_value="12"))
    with pytest.raises(CustomFieldError):
        validate_definition(_create(type="switch", default_value=1))
    with pytest.raises(CustomFieldError):
        validate_definition(
            _create(
                type="select",
                options=_options("high"),
                default_value="low",
            )
        )
    valid = validate_definition(
        _create(type="select", options=_options("high"), default_value="high")
    )
    assert valid["default_value"] == "high"


def test_field_count_guardrail():
    defs = [
        SimpleNamespace(key=f"f{index}", filterable=False, sortable=False)
        for index in range(50)
    ]
    with pytest.raises(CustomFieldError) as caught:
        validate_definition(_create(), defs=defs)
    assert caught.value.code == OUT_OF_RANGE


def test_filter_sort_guardrail():
    defs = [
        SimpleNamespace(key=f"f{index}", filterable=True, sortable=False)
        for index in range(10)
    ]
    with pytest.raises(CustomFieldError):
        validate_definition(_create(filterable=True), defs=defs)


def test_text_to_textarea_is_the_only_type_change_with_data():
    stored = _stored(type="text")
    allowed = validate_definition(
        CustomFieldDefUpdate(type="textarea"), existing=stored, has_data=True
    )
    assert allowed["type"] == "textarea"

    with pytest.raises(CustomFieldError) as caught:
        validate_definition(
            CustomFieldDefUpdate(type="number"), existing=stored, has_data=True
        )
    assert caught.value.code == SCHEMA_CHANGED

    without_data = validate_definition(
        CustomFieldDefUpdate(type="number"), existing=stored, has_data=False
    )
    assert without_data["type"] == "number"


def test_number_config_only_widens_with_data():
    stored = _stored(type="number", config={"min": 1, "max": 5, "precision": 2})
    widened = validate_definition(
        CustomFieldDefUpdate(config={"min": 0, "max": 10, "precision": 3}),
        existing=stored,
        has_data=True,
    )
    assert widened["config"] == {"min": 0, "max": 10, "precision": 3}

    for narrowed in (
        {"min": 2, "max": 5, "precision": 2},
        {"min": 1, "max": 4, "precision": 2},
        {"min": 1, "max": 5, "precision": 1},
        {"min": 1, "max": 5},
    ):
        with pytest.raises(CustomFieldError) as caught:
            validate_definition(
                CustomFieldDefUpdate(config=narrowed),
                existing=stored,
                has_data=True,
            )
        assert caught.value.code == OUT_OF_RANGE

    narrowed = validate_definition(
        CustomFieldDefUpdate(config={"min": 2, "max": 4, "precision": 2}),
        existing=stored,
        has_data=False,
    )
    assert narrowed["config"] == {"min": 2, "max": 4, "precision": 2}


def test_select_options_can_only_be_added_or_archived():
    stored = _stored(
        type="select",
        config={},
        options=_options("high", "low"),
    )
    added = validate_definition(
        CustomFieldDefUpdate(
            options=[
                {"value": "high", "label": {"en": "High"}},
                {"value": "low", "label": {"en": "Low"}, "archived": True},
                {"value": "medium", "label": {"en": "Medium"}},
            ]
        ),
        existing=stored,
    )
    assert [option["value"] for option in added["options"]] == [
        "high",
        "low",
        "medium",
    ]

    with pytest.raises(CustomFieldError) as caught:
        validate_definition(
            CustomFieldDefUpdate(options=[{"value": "high", "label": {"en": "High"}}]),
            existing=stored,
        )
    assert caught.value.code == INVALID_OPTION


@pytest.mark.parametrize("value", ["hello", ""])
def test_text_values(value: str):
    assert validate_value(_field(), value) == value


@pytest.mark.parametrize("value", ["a\x00b", "a\x1fb", "a\nb", 12, None])
def test_text_rejects_control_characters_and_non_strings(value):
    with pytest.raises(CustomFieldError):
        validate_value(_field(), value)


def test_text_length_and_format():
    with pytest.raises(CustomFieldError):
        validate_value(_field(config={"max_length": 3}), "abcd")
    assert validate_value(_field(config={"format": "email"}), "a@b.co") == "a@b.co"
    for bad in ("nope", "a@b", "a b@c.co"):
        with pytest.raises(CustomFieldError):
            validate_value(_field(config={"format": "email"}), bad)
    assert validate_value(_field(config={"format": "url"}), "https://x.io") == (
        "https://x.io"
    )
    with pytest.raises(CustomFieldError):
        validate_value(_field(config={"format": "url"}), "ftp://x.io")


def test_textarea_allows_newlines():
    field = _field(type="textarea")
    assert validate_value(field, "line1\nline2\r\nline3") == "line1\nline2\r\nline3"


@pytest.mark.parametrize("value", [0, 42, -1.5, 3])
def test_number_values(value):
    assert validate_value(_field(type="number"), value) == value


@pytest.mark.parametrize("value", [True, "1", None, float("nan"), float("inf")])
def test_bad_numbers_are_rejected(value):
    with pytest.raises(CustomFieldError):
        validate_value(_field(type="number"), value)


def test_number_bounds_and_precision():
    field = _field(type="number", config={"min": 1, "max": 5, "precision": 2})
    assert validate_value(field, 2.25) == 2.25
    for bad in (0, 6, 2.255):
        with pytest.raises(CustomFieldError) as caught:
            validate_value(field, bad)
        assert caught.value.code == OUT_OF_RANGE


def test_switch_is_strictly_boolean():
    field = _field(type="switch")
    assert validate_value(field, False) is False
    for bad in (1, "true", None):
        with pytest.raises(CustomFieldError):
            validate_value(field, bad)


def test_select_keeps_archived_value_but_rejects_new_writes():
    field = _field(
        type="select",
        options=[
            {"value": "high", "label": {"en": "High"}, "archived": False},
            {"value": "old", "label": {"en": "Old"}, "archived": True},
        ],
    )
    assert validate_value(field, "high") == "high"
    assert validate_value(field, "old", existing="old") == "old"
    with pytest.raises(CustomFieldError) as caught:
        validate_value(field, "old")
    assert caught.value.code == INVALID_OPTION
    for bad in ("nope", 3):
        with pytest.raises(CustomFieldError):
            validate_value(field, bad)


def test_multi_select_dedupes_and_honors_archived():
    field = _field(
        type="multiSelect",
        options=[
            {"value": "a", "label": {"en": "A"}, "archived": False},
            {"value": "b", "label": {"en": "B"}, "archived": False},
            {"value": "old", "label": {"en": "Old"}, "archived": True},
        ],
    )
    assert validate_value(field, ["a", "b", "a"]) == ["a", "b"]
    assert validate_value(field, ["old"], existing=["old"]) == ["old"]
    with pytest.raises(CustomFieldError):
        validate_value(field, ["old"])
    with pytest.raises(CustomFieldError):
        validate_value(field, ["a", "nope"])


def test_date_format_and_range():
    field = _field(type="date", config={"min": "2026-01-01", "max": "2026-12-31"})
    assert validate_value(field, "2026-06-01") == "2026-06-01"
    for bad in ("2026-2-1", "2026-13-01", "2026-06-01T00:00:00", "x"):
        with pytest.raises(CustomFieldError):
            validate_value(field, bad)
    for out in ("2025-12-31", "2027-01-01"):
        with pytest.raises(CustomFieldError):
            validate_value(field, out)


def test_datetime_normalizes_to_utc_seconds():
    field = _field(type="datetime")
    assert validate_value(field, "2026-11-20T10:20:30Z") == "2026-11-20T10:20:30Z"
    assert validate_value(field, "2026-11-20T18:20:30+08:00") == (
        "2026-11-20T10:20:30Z"
    )
    assert validate_value(field, "2026-11-20T10:20:30.987Z") == ("2026-11-20T10:20:30Z")
    assert validate_value(field, "2026-11-20T10:20:30") == "2026-11-20T10:20:30Z"
    for bad in ("2026-11-20", "hello", 5):
        with pytest.raises(CustomFieldError):
            validate_value(field, bad)


def test_datetime_range():
    field = _field(
        type="datetime",
        config={"min": "2026-01-01T00:00:00Z", "max": "2026-12-31T23:59:59Z"},
    )
    with pytest.raises(CustomFieldError):
        validate_value(field, "2025-12-31T23:59:59Z")
    with pytest.raises(CustomFieldError):
        validate_value(field, "2027-01-01T00:00:00Z")


def test_archived_code_is_exported_for_callers():
    assert ARCHIVED == "custom_field.archived"


def test_new_control_types_validate_values():
    """upload/richtext/cascader/slider/rate/color/time/daterange rules."""
    assert validate_value(_field(type="richtext"), "a\nb") == "a\nb"
    assert validate_value(_field(type="slider", config={"min": 0, "max": 10}), 7) == 7
    assert validate_value(_field(type="rate", config={"max": 5}), 4) == 4
    assert validate_value(_field(type="time"), "09:30") == "09:30"
    assert validate_value(_field(type="daterange"), ["2026-01-01", "2026-01-31"]) == [
        "2026-01-01",
        "2026-01-31",
    ]
    assert validate_value(_field(type="color"), "#FF0000") == "#ff0000"
    assert validate_value(_field(type="upload"), 12) == 12
    assert validate_value(_field(type="cascader"), [1, 2]) == [1, 2]

    for field_type, bad in [
        ("rate", 9),
        ("time", "9am"),
        ("daterange", ["2026-02-01", "2026-01-01"]),
        ("color", "red"),
        ("upload", "12"),
        ("cascader", []),
    ]:
        config = {"max": 5} if field_type == "rate" else {}
        with pytest.raises(CustomFieldError):
            validate_value(_field(type=field_type, config=config), bad)


def test_new_control_types_accept_definitions():
    for field_type in (
        "upload",
        "richtext",
        "cascader",
        "slider",
        "rate",
        "color",
        "time",
        "daterange",
    ):
        overrides = (
            {"config": {"reference": "department"}}
            if field_type in ("cascader", "reference", "referenceArray")
            else {}
        )
        supplied = validate_definition(_create(type=field_type, **overrides))
        assert supplied["type"] == field_type
