"""Declare ``{module}:export|import`` for every CRUD module (P5-5)."""

from better_crud import get_crud_routes

from app.common.security.permissions import register_module_permissions


def register_import_export_permissions() -> None:
    pairs = tuple(
        (options.feature, action)
        for _router, _controller, options in get_crud_routes()
        if options.feature
        for action in ("export", "import")
    )
    register_module_permissions(pairs)


__all__ = ["register_import_export_permissions"]
