"""Simple fixed-window rate limiter based on the shared Redis extension."""

from collections.abc import Awaitable, Callable

from fastapi import Request

from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import TooManyRequestsError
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
