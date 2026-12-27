"""The single visibility gate for custom field keys (CF-2/CF-4).

Every place that reads, writes, filters or sorts a custom value must ask
``visible_keys``; nothing else may re-implement the role rules. With no user and
outside ``system_context()`` the answer is an empty set (default deny).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from app.modules.custom_field.registry import custom_field_registry

Mode = Literal["read", "write", "filter", "sort"]

_system_context: ContextVar[bool] = ContextVar(
    "custom_fields_system_context", default=False
)


@contextmanager
def system_context() -> Iterator[None]:
    """Explicitly grant full access for a background flow.

    Examples:
        >>> with system_context():
        ...     keys = await visible_keys("toy", None, "read")
    """
    token = _system_context.set(True)
    try:
        yield
    finally:
        _system_context.reset(token)


def _role_ids(user: object | None) -> set[int]:
    roles = getattr(user, "roles", None) or []
    return {
        role_id for role in roles if (role_id := getattr(role, "id", None)) is not None
    }


def _allowed(required: list[int] | None, ids: set[int]) -> bool:
    return not required or bool(set(required) & ids)


async def visible_keys(entity: str, user: object | None, mode: Mode) -> set[str]:
    """Keys ``user`` may use on ``entity`` for ``mode``.

    Archived fields are never visible; ``filter`` and ``sort`` additionally
    require the field's flag and read access, so a hidden field cannot be
    probed through a filter.

    Args:
        entity: The entity id declared by ``__custom_fields_entity__``.
        user: The current user, usually ``request.user``; ``None`` denies all.
        mode: One of ``read``, ``write``, ``filter``, ``sort``.

    Returns:
        The visible keys; empty when there is no context.
    """
    defs = await custom_field_registry.get_defs(entity)
    if _system_context.get():
        return {definition.key for definition in defs}
    if user is None:
        return set()
    ids = _role_ids(user)

    keys: set[str] = set()
    for definition in defs:
        if mode == "write":
            if _allowed(definition.write_roles, ids):
                keys.add(definition.key)
            continue
        readable = _allowed(definition.read_roles, ids)
        if not readable:
            continue
        if mode == "filter" and not definition.filterable:
            continue
        if mode == "sort" and not definition.sortable:
            continue
        keys.add(definition.key)
    return keys
