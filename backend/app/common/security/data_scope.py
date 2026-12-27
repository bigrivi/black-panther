"""Row level data scope (P4-7).

The scope belongs to a role; a user's effective scope is the union of the
scopes of its active roles (see ``docs/design/data-scope.md``). Only models
that opt in (``OwnedMixin``) are scoped, so system modules such as ``user`` or
``role`` keep their current behaviour.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import false, or_, select
from sqlalchemy.sql.elements import ColumnElement
from starlette.requests import Request

from app.modules.role.enums import DataScope

if TYPE_CHECKING:
    from app.modules.user.models import CurrentUser


def effective_data_scopes(user: CurrentUser | None) -> set[DataScope] | None:
    """Resolve the caller's data scope.

    Args:
        user: The authenticated identity, or ``None`` outside a request.

    Returns:
        ``None`` when the caller sees everything (no identity, a superuser, or
        any ``ALL`` role), otherwise the union of the active role scopes.
    """
    if user is None or getattr(user, "is_superuser", False):
        return None
    scopes: set[DataScope] = set()
    now = datetime.now()
    for role in getattr(user, "roles", None) or []:
        if not role.valid_state:
            continue
        if role.expiry_at is not None and role.expiry_at < now:
            continue
        scopes.add(DataScope(role.data_scope))
    if DataScope.ALL in scopes:
        return None
    return scopes


def data_scope_condition(
    entity: type,
    request: Request | None,
    owner_field: str = "created_by",
) -> ColumnElement[bool] | None:
    """Build the ``WHERE`` clause that limits rows to the caller's scope.

    Args:
        entity: The model class being queried.
        request: The current request; ``None`` means an internal call, which is
            deliberately not filtered (the caller owns the check).
        owner_field: Column holding the creator, ``user_id`` for the log tables.

    Returns:
        ``None`` when the caller is unrestricted, ``false()`` when the scope
        cannot match anything, otherwise a boolean expression.
    """
    if request is None:
        return None
    user = getattr(request, "user", None)
    if user is None:
        return None
    scopes = effective_data_scopes(user)
    if scopes is None:
        return None

    conditions = []
    department_column = getattr(entity, "department_id", None)
    if department_column is not None:
        from app.modules.department.models import Department

        department_id = getattr(user, "department_id", None)
        department_path = getattr(user, "department_path", None)
        if DataScope.DEPARTMENT_AND_BELOW in scopes and department_path:
            conditions.append(
                department_column.in_(
                    select(Department.id).where(
                        Department.path.like(f"{department_path}%")
                    )
                )
            )
        if DataScope.DEPARTMENT in scopes and department_id is not None:
            conditions.append(department_column == department_id)

    owner_column = getattr(entity, owner_field, None)
    if DataScope.SELF in scopes and owner_column is not None:
        conditions.append(owner_column == user.id)

    if not conditions:
        # Fail closed: a scope that cannot be expressed matches no rows.
        return false()
    return or_(*conditions)
