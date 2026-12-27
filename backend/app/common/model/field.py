from enum import Enum
from typing import Any

from pydantic_core import PydanticUndefined
from sqlmodel import Field as SQLModelField

from app.common.value_types import ValueType
from app.enums import IntEnumType


def Field(
    *,
    default: Any = PydanticUndefined,
    priority: int | None = None,
    enum: Enum | None = None,
    value_type: ValueType | str | None = None,
    reference: str | None = None,
    hide_in_list: bool | None = None,
    search_key: str | None = None,
    exportable: bool = True,
    searchable: bool = False,
    sensitive: bool = False,
    visible_when: dict | None = None,
    matches: str | None = None,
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
        value_type: Frontend control type; inferred from the annotation when omitted
        reference: Related module name
        hide_in_list: Whether to hide the field in list views
        search_key: Field name used for searching
        exportable: Whether import/export may include the field (P5-5)
        searchable: Whether global search may query the field (P5-9)
        sensitive: Mask string values in API responses (except the owner's
            own record), exports and the audit trail (follow-up)
        visible_when: Conditional display rule for generated forms, e.g.
            ``{"field": "type", "equals": "text"}``, ``{"field": "x", "in": [1, 2]}``
            or ``{"field": "x", "notEmpty": True}``; hidden fields stay on the
            server side untouched
        matches: Name of a sibling field this value must equal (confirm
            password style); enforced in generated forms
        schema_extra: Extra JSON Schema configuration
        **kwargs: Forwarded to sqlmodel.Field

    Returns:
        Configured field info
    """
    if (
        enum is not None
        and kwargs.get("sa_type", PydanticUndefined) is PydanticUndefined
    ):
        kwargs["sa_type"] = IntEnumType(enum_class=enum)

    extra = dict(schema_extra or {})
    json_extra = dict(extra.get("json_schema_extra") or {})
    if value_type:
        # Coerce through the enum so a typo fails at import time.
        json_extra["valueType"] = str(ValueType(value_type))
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
    json_extra["exportable"] = exportable
    if searchable:
        json_extra["searchable"] = True
    if sensitive:
        json_extra["sensitive"] = True
    if visible_when:
        json_extra["visibleWhen"] = visible_when
    if matches:
        json_extra["matches"] = matches
    if priority is not None:
        json_extra["priority"] = priority
    if json_extra:
        extra["json_schema_extra"] = json_extra
        kwargs["schema_extra"] = extra

    return SQLModelField(default=default, **kwargs)
