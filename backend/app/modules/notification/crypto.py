"""Encrypt channel secrets at rest (P5-6)."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config.settings import settings
from app.exception import errors

SECRET_HINTS = ("password", "secret", "token", "key")
PREFIX = "enc:"


def _fernet() -> Fernet:
    key = settings.SECRETS_ENCRYPTION_KEY
    if not key:
        raise errors.BadRequestError(
            msg="SECRETS_ENCRYPTION_KEY is required for notification channels"
        )
    try:
        return Fernet(key)
    except Exception as exc:  # invalid base64/key length
        raise errors.ServerError(msg="SECRETS_ENCRYPTION_KEY is invalid") from exc


def _is_secret(name: str) -> bool:
    lowered = name.lower()
    return any(hint in lowered for hint in SECRET_HINTS)


def encrypt_config(config: dict) -> dict:
    """Encrypt values whose key looks secret; other values stay readable."""
    fernet = _fernet()
    result = {}
    for key, value in (config or {}).items():
        if (
            isinstance(value, str)
            and value
            and _is_secret(key)
            and not value.startswith(PREFIX)
        ):
            result[key] = PREFIX + fernet.encrypt(value.encode()).decode()
        else:
            result[key] = value
    return result


def decrypt_config(config: dict) -> dict:
    """Decrypt ``enc:`` values; unreadable values are dropped."""
    fernet = _fernet()
    result = {}
    for key, value in (config or {}).items():
        if isinstance(value, str) and value.startswith(PREFIX):
            try:
                result[key] = fernet.decrypt(value[len(PREFIX) :].encode()).decode()
            except InvalidToken:
                continue
        else:
            result[key] = value
    return result


def mask_config(config: dict) -> dict:
    """Replace secret values with ``***`` for API responses."""
    return {
        key: ("***" if _is_secret(key) and value else value)
        for key, value in (config or {}).items()
    }


__all__ = ["decrypt_config", "encrypt_config", "mask_config"]
