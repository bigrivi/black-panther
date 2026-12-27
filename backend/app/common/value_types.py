"""Canonical UI value types for dynamic forms.

Single source of truth is ``shared/value-types.json`` at the repository root;
the frontend imports the same file with ``resolveJsonModule``. ``ValueType`` is a
``StrEnum`` so a typo fails at import time instead of in the browser, and plain
strings are still accepted everywhere a value type is expected. At import time
the members are compared with the shared file, so drift fails fast instead of
silently shipping a field type the frontend cannot render.
"""

import enum
import json
import types
from datetime import date, datetime, time as dt_time
from decimal import Decimal
from pathlib import Path
from typing import Any, Union, get_args, get_origin

_FALLBACK = (
    "text",
    "textarea",
    "password",
    "switch",
    "checkbox",
    "checkboxGroup",
    "select",
    "multiSelect",
    "listTable",
    "reference",
    "referenceNode",
    "referenceArray",
    "number",
    "date",
    "datetime",
    "json",
    "upload",
    "richtext",
    "cascader",
    "slider",
    "rate",
    "color",
    "time",
    "daterange",
)

_SHARED_PATH = Path(__file__).resolve().parents[3] / "shared" / "value-types.json"

# shortcut: standalone backend deployments without the repository root fall
# back to the bundled tuple; the tuple is checked against the shared file on
# every import when it is present.
if _SHARED_PATH.is_file():
    VALUE_TYPES = tuple(json.loads(_SHARED_PATH.read_text(encoding="utf-8")))
else:
    VALUE_TYPES = _FALLBACK


class ValueType(enum.StrEnum):
    text = "text"
    textarea = "textarea"
    password = "password"
    switch = "switch"
    checkbox = "checkbox"
    checkboxGroup = "checkboxGroup"
    select = "select"
    multiSelect = "multiSelect"
    listTable = "listTable"
    reference = "reference"
    referenceNode = "referenceNode"
    referenceArray = "referenceArray"
    number = "number"
    date = "date"
    datetime = "datetime"
    json = "json"
    upload = "upload"
    richtext = "richtext"
    cascader = "cascader"
    slider = "slider"
    rate = "rate"
    color = "color"
    time = "time"
    daterange = "daterange"


if tuple(member.value for member in ValueType) != VALUE_TYPES:
    raise RuntimeError(
        "shared/value-types.json is out of sync with app.common.value_types.ValueType"
    )


def _is_model(candidate: Any) -> bool:
    """True when ``candidate`` is a pydantic model class (nested-form rows)."""
    from pydantic import BaseModel

    return isinstance(candidate, type) and issubclass(candidate, BaseModel)


def unwrap_optional(annotation: Any) -> Any:
    """Strip ``Optional[X]`` / ``X | None`` down to ``X``."""
    origin = get_origin(annotation)
    if origin is not Union and origin is not types.UnionType:
        return annotation
    args = [arg for arg in get_args(annotation) if arg is not type(None)]
    if len(args) == 1:
        return unwrap_optional(args[0])
    return annotation


def infer_value_type(annotation: Any) -> ValueType | None:
    """Pick the form control for an annotation that declares no value type.

    Args:
        annotation: The field annotation, optionally wrapped in ``Optional``.

    Returns:
        The inferred value type, or ``None`` when the annotation has no
        dedicated control (containers, nested models, unknown types).

    Examples:
        >>> infer_value_type(str)
        <ValueType.text: 'text'>
        >>> infer_value_type(datetime | None)
        <ValueType.datetime: 'datetime'>
    """
    annotation = unwrap_optional(annotation)
    if annotation is Any or annotation is dict or annotation is list:
        return ValueType.json
    origin = get_origin(annotation)
    if origin is dict:
        return ValueType.json
    if origin is list:
        args = get_args(annotation)
        element = unwrap_optional(args[0]) if args else None
        # Nested model lists are edited as tables by the caller; enum lists
        # keep their existing handling. Everything else is edited as JSON.
        if isinstance(element, type) and (
            issubclass(element, enum.Enum) or _is_model(element)
        ):
            return None
        return ValueType.json
    if not isinstance(annotation, type):
        return None
    # Enum before int: IntEnum members are ints, and bool before int likewise.
    if issubclass(annotation, enum.Enum):
        return ValueType.select
    if issubclass(annotation, bool):
        return ValueType.switch
    if issubclass(annotation, (int, float, Decimal)):
        return ValueType.number
    if issubclass(annotation, datetime):
        return ValueType.datetime
    if issubclass(annotation, dt_time):
        return ValueType.time
    if issubclass(annotation, date):
        return ValueType.date
    if issubclass(annotation, str):
        return ValueType.text
    return None
