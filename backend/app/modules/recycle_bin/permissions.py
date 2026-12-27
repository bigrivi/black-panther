"""Declare ``{module}:recycle|restore|purge`` for every soft-delete feature."""

from app.common.security.permissions import register_module_permissions

from .registry import RECYCLE_ACTIONS, recycle_targets


def register_recycle_permissions() -> None:
    """Register the dynamic permissions once every router is imported."""
    pairs = tuple(
        (feature, action) for feature in recycle_targets() for action in RECYCLE_ACTIONS
    )
    register_module_permissions(pairs)


__all__ = ["register_recycle_permissions"]
