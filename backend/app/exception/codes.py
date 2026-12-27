"""Stable machine readable error codes (P4-14).

The HTTP status stays in ``code`` and the human text stays in ``msg``; this
string rides alongside both as ``error_code`` so the frontend can translate it
without parsing messages. Codes are part of the public API: rename one and any
client override breaks.
"""

from enum import StrEnum

__all__ = ["ErrorCode"]


class ErrorCode(StrEnum):
    """Error codes the frontend ships translations for."""

    AUTH_INVALID_CREDENTIALS = "auth.invalid_credentials"
    AUTH_CAPTCHA_EXPIRED = "auth.captcha_expired"
    AUTH_CAPTCHA_INVALID = "auth.captcha_invalid"
    AUTH_ACCOUNT_INACTIVE = "auth.account_inactive"
    AUTH_ACCOUNT_LOCKED = "auth.account_locked"
    AUTH_NOT_AUTHENTICATED = "auth.not_authenticated"
    AUTH_TOKEN_EXPIRED = "auth.token_expired"
    AUTH_TOKEN_INVALID = "auth.token_invalid"
    PERMISSION_DENIED = "permission.denied"
    REQUEST_RATE_LIMITED = "request.rate_limited"
    REQUEST_DUPLICATE_SUBMIT = "request.duplicate_submit"
    USER_AVATAR_INVALID = "user.avatar_invalid"
    ROLE_NOT_FOUND = "role.not_found"
