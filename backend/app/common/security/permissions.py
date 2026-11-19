"""Custom (non-CRUD) permissions declared in one place.

Each entry is a ``(resource_key, action_name)`` pair, rendered as
``resource:action``. Declaring them here lets ``RequestPermission`` reject
typos at import time (i.e. at application startup) instead of failing with a
silent 403 at runtime. CRUD routes derive their permission from
``feature``/``action`` and are not listed here.

``sync_permissions`` inserts these rows (and the CRUD ones) at startup and from
``python -m app.cli seed``, so nothing has to be maintained by hand.
"""

CUSTOM_PERMISSIONS: list[tuple[str, str]] = [
    ("role", "authorize"),
    ("role", "add_user"),
    ("role", "remove_user"),
    ("user", "update_password"),
    ("attachment_file", "upload"),
    ("attachment_file", "download"),
    ("online_user", "list"),
    ("online_user", "kick"),
    ("api_token", "list"),
    ("api_token", "revoke"),
    ("job", "list"),
    ("job", "update"),
    ("job", "run"),
    ("job_log", "list"),
]

CUSTOM_PERMISSION_VALUES: frozenset[str] = frozenset(
    f"{resource}:{action}" for resource, action in CUSTOM_PERMISSIONS
)

#: Permissions declared by ``module.py`` manifests, filled at startup before any
#: router is imported (``RequestPermission`` validates in its constructor).
MODULE_PERMISSIONS: list[tuple[str, str]] = []


def register_module_permissions(pairs: tuple[tuple[str, str], ...]) -> None:
    """Make a module's own permissions declarable by ``RequestPermission``."""
    for pair in pairs:
        if pair not in MODULE_PERMISSIONS:
            MODULE_PERMISSIONS.append(pair)


def declared_custom_permissions() -> list[tuple[str, str]]:
    """Every custom permission: the static list plus the module manifests."""
    return [*CUSTOM_PERMISSIONS, *MODULE_PERMISSIONS]


def declared_custom_permission_values() -> frozenset[str]:
    """The ``resource:action`` spelling of :func:`declared_custom_permissions`."""
    return frozenset(f"{r}:{a}" for r, a in declared_custom_permissions())
