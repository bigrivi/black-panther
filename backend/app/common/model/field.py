from enum import Enum
from typing import Any, Literal

from sqlmodel import Field as SQLModelField
from sqlmodel._compat import Undefined
from sqlmodel.main import FieldInfo as SQLFieldInfo

from app.enums import IntEnumType

ValueType = Literal[
    "text",
    "textarea",
    "switch",
    "select",
    "multiSelect",
    "password",
    "checkbox",
    "listTable",
    "checkboxGroup",
    "reference",
    "referenceNode",
    "referenceArray",
]


class ExportFieldInfo(SQLFieldInfo):
    """Field info carrying export metadata.

    ``Exporter`` relies on label/order/value_enum to render headers and enum
    values.
    """

    label: str | None = None
    order: int | None = None
    value_enum: dict | None = None
    is_seq: bool = False
    priority: int | None = None
    enum: Enum | None = None
    value_type: ValueType | None = None


FieldInfo = ExportFieldInfo


def Field(
    *,
    default: Any = Undefined,
    priority: int | None = None,
    enum: Enum | None = None,
    value_type: ValueType | None = None,
    reference: str | None = None,
    hide_in_list: bool | None = None,
    search_key: str | None = None,
    schema_extra: dict[str, Any] | None = None,
    **kwargs: Any,
) -> Any:
    """Build a field and attach frontend rendering metadata on top of sqlmodel.Field.

    The extra information is written into json_schema_extra and consumed by the
    frontend through /api/schema/{module}.

    Args:
        default: Field default value
        priority: Ordering priority in forms; higher values come first
        enum: Optional enum, mapped to a TINYINT column and exposed as options
        value_type: Frontend control type
        reference: Related module name
        hide_in_list: Whether to hide the field in list views
        search_key: Field name used for searching
        schema_extra: Extra JSON Schema configuration
        **kwargs: Forwarded to sqlmodel.Field

    Returns:
        Configured field info
    """
    if enum is not None and kwargs.get("sa_type", Undefined) is Undefined:
        kwargs["sa_type"] = IntEnumType(enum_class=enum)

    extra = dict(schema_extra or {})
    json_extra = dict(extra.get("json_schema_extra") or {})
    if value_type:
        json_extra["valueType"] = value_type
    if enum:
        json_extra["options"] = [
            {
                "label": item.name_ if hasattr(item, "name_") else item.name,
                "value": item.value,
            }
            for item in enum
        ]
    if reference:
        json_extra["reference"] = reference
    if hide_in_list is not None:
        json_extra["hideInList"] = hide_in_list
    if search_key is not None:
        json_extra["search_key"] = search_key
    if priority is not None:
        json_extra["priority"] = priority
    if json_extra:
        extra["json_schema_extra"] = json_extra
        kwargs["schema_extra"] = extra

    field_info = SQLModelField(default, **kwargs)
    field_info.priority = priority
    field_info.enum = enum
    field_info.value_type = value_type
    return field_info
