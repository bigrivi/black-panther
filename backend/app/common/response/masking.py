"""Masking for fields declared ``sensitive=True`` (follow-up to P5).

Responses pass through ``ResponseModel``, so masking here covers the dynamic
CRUD routes and the hand-written endpoints alike. Only string values are
masked; the field owner (same ``id`` as the current user) sees the real
value, e.g. on their own profile. Entities are shallow-copied first so the
session objects are never mutated.
"""

import copy
from typing import Any

MASKED = "***"


def sensitive_fields(model: type) -> frozenset[str]:
    """Field names declared sensitive on a (SQLModel) class."""
    fields = getattr(model, "model_fields", None) or {}
    names = set()
    for name, field in fields.items():
        extra = field.json_schema_extra or {}
        if isinstance(extra, dict) and extra.get("sensitive"):
            names.add(name)
    return frozenset(names)


def _current_user_id() -> int | None:
    try:
        from app.middleware.request_context import get_request

        request = get_request()
    except Exception:  # noqa: BLE001 - no request context outside HTTP calls
        return None
    user = getattr(request, "user", None) if request is not None else None
    return getattr(user, "id", None)


def mask_entity(entity: Any) -> Any:
    """Return a copy of ``entity`` with sensitive string fields masked."""
    fields = sensitive_fields(type(entity))
    if not fields:
        return entity
    if getattr(entity, "id", None) is not None and entity.id == _current_user_id():
        return entity
    masked = copy.copy(entity)
    for name in fields:
        value = getattr(masked, name, None)
        if isinstance(value, str) and value:
            setattr(masked, name, MASKED)
    return masked


def mask_sensitive_data(data: Any) -> Any:
    """Mask entities, lists of entities and paginated pages in a response."""
    if data is None or isinstance(data, (str, int, float, bool, dict)):
        return data
    if isinstance(data, (list, tuple)):
        return [mask_sensitive_data(item) for item in data]
    items = getattr(data, "items", None)
    if type(data).__name__ == "Page" and isinstance(items, list):
        page = copy.copy(data)
        page.items = [mask_sensitive_data(item) for item in items]
        return page
    if hasattr(type(data), "model_fields"):
        return mask_entity(data)
    return data
