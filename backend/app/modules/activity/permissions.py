"""Declare ``{module}:comment`` and ``activity:moderate`` (P5-7)."""

from better_crud import get_crud_routes

from app.common.security.permissions import register_module_permissions
from app.config.settings import settings


def register_activity_permissions() -> None:
    excluded = set(settings.ACTIVITY_EXCLUDE)
    pairs = [
        (options.feature, "comment")
        for _router, _controller, options in get_crud_routes()
        if options.feature and options.feature not in excluded
    ]
    pairs.append(("activity", "moderate"))
    register_module_permissions(tuple(pairs))


__all__ = ["register_activity_permissions"]
