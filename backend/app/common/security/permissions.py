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
    ("job", "list"),
    ("job", "update"),
    ("job", "run"),
    ("job_log", "list"),
]

CUSTOM_PERMISSION_VALUES: frozenset[str] = frozenset(
    f"{resource}:{action}" for resource, action in CUSTOM_PERMISSIONS
)
