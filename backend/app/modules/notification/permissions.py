"""Notification channel permissions (P5-6)."""

from app.exception import errors


def require(user, permission: str) -> None:
    if permission not in (getattr(user, "permissions", None) or []):
        raise errors.ForbiddenError(msg="Permission denied")
