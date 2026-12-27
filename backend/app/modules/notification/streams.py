"""SSE stream registry (P5-6).

Each stream registers itself in a per-user sorted set. When a user exceeds the
configured limit the oldest stream is asked to close instead of rejecting the
new one, so a stale tab never locks the user out of live updates.
"""

import time

from app.config.settings import settings
from app.extensions import redis_client

STREAM_SET_TTL_SECONDS = 3600
CLOSED_TTL_SECONDS = 60


def _streams_key(user_id: int) -> str:
    return f"notify:streams:{user_id}"


def _closed_key(stream_id: str) -> str:
    return f"notify:closed:{stream_id}"


def control_channel(user_id: int) -> str:
    """Channel carrying close requests for one user's streams."""
    return f"notify:control:{user_id}"


async def claim_stream(user_id: int, stream_id: str, limit: int) -> bool:
    """Register a stream and close the oldest one when the limit is exceeded.

    Args:
        user_id: Owner of the stream.
        stream_id: Unique id for this connection.
        limit: Maximum concurrent streams for the user.

    Returns:
        False when this stream was itself closed immediately, true otherwise.
    """
    key = _streams_key(user_id)
    await redis_client.zadd(key, {stream_id: time.time()})
    await redis_client.expire(key, STREAM_SET_TTL_SECONDS)
    if await redis_client.zcard(key) > limit:
        oldest = await redis_client.zrange(key, 0, 0)
        if oldest and oldest[0] != stream_id:
            await close_stream(user_id, oldest[0])
    return not await is_closed(stream_id)


async def close_stream(user_id: int, stream_id: str) -> None:
    """Remove a stream and tell its connection to stop."""
    await redis_client.zrem(_streams_key(user_id), stream_id)
    await redis_client.set(_closed_key(stream_id), "1", ex=CLOSED_TTL_SECONDS)
    await redis_client.publish(control_channel(user_id), stream_id)


async def release_stream(user_id: int, stream_id: str) -> None:
    """Forget a finished stream without leaving a close marker behind."""
    await redis_client.zrem(_streams_key(user_id), stream_id)
    await redis_client.delete(_closed_key(stream_id))


async def is_closed(stream_id: str) -> bool:
    """Whether the stream was asked to close while it was reconnecting."""
    return bool(await redis_client.exists(_closed_key(stream_id)))


def stream_limit() -> int:
    """The configured per-user concurrent stream limit."""
    return settings.NOTIFY_MAX_STREAMS_PER_USER
