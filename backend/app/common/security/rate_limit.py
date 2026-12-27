"""Simple fixed-window rate limiter based on the shared Redis extension."""

import hashlib
from collections.abc import Awaitable, Callable

from fastapi import Request

from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import BadRequestError, TooManyRequestsError
from app.extensions import redis_client

RATE_LIMIT_KEY_PREFIX = "rate_limit"


def rate_limit(
    times: int | None = None,
    seconds: int | None = None,
    *,
    scope: str = "",
    per_user: bool = False,
) -> Callable[[Request], Awaitable[None]]:
    """Build a FastAPI dependency that limits requests per client IP.

    Args:
        times: max requests allowed per window; defaults to settings.RATE_LIMIT_TIMES
        seconds: window length in seconds; defaults to settings.RATE_LIMIT_SECONDS
        scope: optional suffix so different endpoints get independent counters
        per_user: key the counter by the authenticated user id instead of the
            client IP; the JWT middleware must have set ``request.user``

    Returns:
        A dependency raising TooManyRequestsError when the limit is exceeded.
    """
    window_times = times if times is not None else settings.RATE_LIMIT_TIMES
    window_seconds = seconds if seconds is not None else settings.RATE_LIMIT_SECONDS

    async def check(request: Request) -> None:
        identity = f"user:{request.user.id}" if per_user else request.client.host
        key = f"{RATE_LIMIT_KEY_PREFIX}:{identity}:{scope or request.url.path}"
        count = await redis_client.incr(key)
        if count == 1:
            await redis_client.expire(key, window_seconds)
        if count > window_times:
            raise TooManyRequestsError(
                msg="Too many requests, please try again later",
                error_code=ErrorCode.REQUEST_RATE_LIMITED,
            )

    return check


def repeat_submit(
    seconds: int = 10,
    *,
    scope: str = "",
) -> Callable[[Request], Awaitable[None]]:
    """Reject an identical resubmit inside a short window (RuoYi-style).

    The key is the ``Idempotency-Key`` header when present, otherwise a hash
    of the request body. Identity is the authenticated user id when available,
    falling back to the client IP.

    Args:
        seconds: duplicate window in seconds
        scope: suffix so different endpoints keep independent keys

    Returns:
        A dependency raising BadRequestError on a duplicate submit.
    """
    suffix = scope or "repeat_submit"

    async def check(request: Request) -> None:
        user_id = getattr(getattr(request, "user", None), "id", None)
        identity = f"user:{user_id}" if user_id is not None else request.client.host
        idempotency_key = request.headers.get("Idempotency-Key")
        if not idempotency_key:
            body = await request.body()
            idempotency_key = hashlib.sha256(body).hexdigest()
        key = f"{RATE_LIMIT_KEY_PREFIX}:repeat:{identity}:{suffix}:{idempotency_key}"
        created = await redis_client.set(key, "1", nx=True, ex=seconds)
        if not created:
            raise BadRequestError(
                msg="Duplicate submit, please do not resend",
                error_code=ErrorCode.REQUEST_DUPLICATE_SUBMIT,
            )

    return check
