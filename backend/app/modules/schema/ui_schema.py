"""Build the UI schema contract (v1) for dynamic modules.

The frontend renders every dynamic module from this payload alone, so the
contract is deliberately flat and fully camelCased. ``format=jsonschema`` on
the same endpoint still returns the raw pydantic schema during the transition.
"""

from __future__ import annotations

import enum
import types
from typing import Any, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic_core import PydanticUndefined

UI_SCHEMA_VERSION = 1

# Keys of ``validation``; every entry stays present so the frontend can read
# them without optional chaining.
EMPTY_VALIDATION: dict[str, Any] = {
    "minLength": None,
    "maxLength": None,
    "pattern": None,
    "min": None,
    "max": None,
}

_CONSTRAINT_KEYS = (
    ("min_length", "minLength"),
    ("max_length", "maxLength"),
    ("pattern", "pattern"),
    ("gt", "min"),
    ("ge", "min"),
    ("lt", "max"),
    ("le", "max"),
)


def _unwrap_optional(annotation: Any) -> Any:
    """Strip ``Optional[X]`` / ``X | None`` down to ``X``."""
    origin = get_origin(annotation)
    if origin is not Union and origin is not types.UnionType:
        return annotation
    args = [arg for arg in get_args(annotation) if arg is not type(None)]
    if len(args) == 1:
        return _unwrap_optional(args[0])
    return annotation


def _is_enum(annotation: Any) -> bool:
    return isinstance(annotation, type) and issubclass(annotation, enum.Enum)


def _is_read_only(name: str, field_info: Any) -> bool:
    """Primary keys are server-assigned; the frontend must not render them.

    Models that re-declare ``id`` (the public DTOs) lose the ``primary_key``
    metadata, so the conventional name is the fallback.
    """
    if name == "id":
        return True
    return any(
        getattr(meta, "primary_key", None) is True for meta in field_info.metadata
    )


def _default_of(field_info: Any) -> Any:
    """Return the declared default without invoking factories.

    Callable factories (``datetime.now``) would make the payload and its
    snapshot change on every request, so they collapse to ``None``.
    """
    default = field_info.default
    if default is PydanticUndefined:
        return None
    if isinstance(default, enum.Enum):
        return default.value
    return default


def _validation_of(field_info: Any) -> dict[str, Any]:
    validation = dict(EMPTY_VALIDATION)
    for meta in field_info.metadata:
        for attr, key in _CONSTRAINT_KEYS:
            value = getattr(meta, attr, None)
            if value is None or validation[key] is not None:
                continue
            validation[key] = str(value) if attr == "pattern" else value
    return validation


def _model_of_list(annotation: Any) -> type[BaseModel] | None:
    if get_origin(annotation) is not list:
        return None
    element = _unwrap_optional(get_args(annotation)[0])
    if isinstance(element, type) and issubclass(element, BaseModel):
        return element
    return None


def _build_field(
    name: str,
    field_info: Any,
    kind: str,
    module: str,
    seen: frozenset[type[BaseModel]],
) -> dict[str, Any]:
    extra = field_info.json_schema_extra or {}
    item = None
    element = _model_of_list(_unwrap_optional(field_info.annotation))
    if element is not None and not extra.get("reference"):
        # Nested models are edited in place; references are fetched from their
        # own endpoint instead. A self-referencing model stops at the second
        # level rather than recursing forever.
        item = {"fields": _build_fields(element, kind, module, seen)}
    value_type = extra.get("valueType") or ("listTable" if item else None)
    return {
        "name": name,
        "type": value_type,
        "label": field_info.title or name,
        "labelKey": f"{module}.fields.{name}",
        "description": field_info.description,
        "required": field_info.is_required(),
        "default": _default_of(field_info),
        "readOnly": _is_read_only(name, field_info),
        "hideInList": bool(extra.get("hideInList", False)),
        "priority": extra.get("priority") or 0,
        "options": extra.get("options"),
        "reference": extra.get("reference"),
        "searchKey": extra.get("search_key"),
        "validation": _validation_of(field_info),
        "item": item,
    }


def _build_fields(
    model: type[BaseModel],
    kind: str,
    module: str,
    seen: frozenset[type[BaseModel]],
) -> list[dict[str, Any]]:
    if model in seen:
        return []
    seen = seen | {model}
    fields = [
        _build_field(name, field_info, kind, module, seen)
        for name, field_info in model.model_fields.items()
    ]
    # Stable sort: equal priorities keep the declaration order.
    return sorted(fields, key=lambda field: -field["priority"])


def build_ui_schema(model: type[BaseModel], kind: str, module: str) -> dict[str, Any]:
    """Describe one dynamic module form or list for the frontend.

    Args:
        model: The DTO rendered by the page (``serialize`` for lists, ``dto``
            for create/edit).
        kind: One of ``list``, ``create``, ``edit``.
        module: Feature name, used to build the i18n label keys.

    Returns:
        The UI schema payload described by contract version 1.
    """
    return {
        "version": UI_SCHEMA_VERSION,
        "module": module,
        "kind": kind,
        "fields": _build_fields(model, kind, module, frozenset()),
    }
