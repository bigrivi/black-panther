"""Redis-backed login sessions (P4-3).

One session is one successful login; its id travels in the JWT ``sid`` claim, so
deleting a session invalidates every access and refresh token issued for that
device while the user's other devices keep working.

Keys (all under the ``session`` prefix, so one ``delete_prefix`` clears them):

- ``session:{user_id}:{sid}`` hash: identity snapshot, ip, user agent, os,
  browser, device, login_time, last_seen (epoch seconds).
- ``session_owner:{sid}``: the owning user id, so an admin can kick by ``sid``.
- ``session_index:{user_id}`` sorted set of the user's sids, scored by
  last_seen.
- ``session_index`` sorted set of ``{user_id}:{sid}`` for every session,
  scored by last_seen, so the admin list never scans the keyspace.

shortcut: an expired session leaves its sorted-set members behind until it is
paged past (they are dropped on sight). TTL is a week, so the drift is small.
"""

import time
from datetime import datetime
from typing import Any
from uuid import uuid4

from fastapi import Request

from app.config.settings import settings
from app.exception.errors import TokenError
from app.extensions.redis import redis_client
from app.utils.request import get_request_ip, get_user_agent_info


def new_session_id() -> str:
    """A fresh, unguessable session id."""
    return uuid4().hex


def _hash_key(user_id: int, sid: str) -> str:
    return f"{settings.SESSION_REDIS_PREFIX}:{user_id}:{sid}"


def _owner_key(sid: str) -> str:
    return f"{settings.SESSION_OWNER_REDIS_PREFIX}:{sid}"


def _user_index_key(user_id: int) -> str:
    return f"{settings.SESSION_INDEX_REDIS_PREFIX}:{user_id}"


def _global_index_key() -> str:
    return settings.SESSION_INDEX_REDIS_PREFIX


def _member(user_id: int, sid: str) -> str:
    return f"{user_id}:{sid}"


def _public(user_id: int, sid: str, raw: dict[str, str]) -> dict[str, Any]:
    return {
        "sid": sid,
        "user_id": user_id,
        "user_name": raw.get("user_name") or None,
        "login_name": raw.get("login_name") or None,
        "ip": raw.get("ip", ""),
        "user_agent": raw.get("user_agent", ""),
        "os": raw.get("os") or None,
        "browser": raw.get("browser") or None,
        "device": raw.get("device") or None,
        "login_time": datetime.fromtimestamp(int(raw["login_time"])),
        "last_seen": datetime.fromtimestamp(int(raw["last_seen"])),
    }


async def create_session(request: Request, user: Any) -> str:
    """Record one login and return its session id.

    Args:
        request: The login request, read for the client ip and user agent.
        user: The authenticated user row.

    Returns:
        The new session id, to be embedded in the token pair.
    """
    sid = new_session_id()
    ua_info = get_user_agent_info(request)
    now = int(time.time())
    ttl = settings.TOKEN_REFRESH_EXPIRE_SECONDS
    key = _hash_key(user.id, sid)
    await redis_client.hset(
        key,
        mapping={
            "user_id": user.id,
            "user_name": user.user_name or "",
            "login_name": user.login_name or "",
            "ip": get_request_ip(request),
            "user_agent": ua_info.user_agent or "",
            "os": ua_info.os or "",
            "browser": ua_info.browser or "",
            "device": ua_info.device or "",
            "login_time": now,
            "last_seen": now,
        },
    )
    await redis_client.expire(key, ttl)
    await redis_client.setex(_owner_key(sid), ttl, user.id)
    await redis_client.zadd(_user_index_key(user.id), {sid: now})
    await redis_client.expire(_user_index_key(user.id), ttl)
    await redis_client.zadd(_global_index_key(), {_member(user.id, sid): now})
    return sid


async def session_exists(user_id: int, sid: str) -> bool:
    """Whether the session is still alive; a kicked session is not."""
    return bool(await redis_client.exists(_hash_key(user_id, sid)))


async def touch_session(user_id: int, sid: str) -> None:
    """Refresh ``last_seen``, at most once per ``SESSION_TOUCH_SECONDS``."""
    key = _hash_key(user_id, sid)
    last_seen = await redis_client.hget(key, "last_seen")
    if last_seen is None:
        return
    now = int(time.time())
    if now - int(last_seen) < settings.SESSION_TOUCH_SECONDS:
        return
    await redis_client.hset(key, "last_seen", now)
    await redis_client.zadd(_user_index_key(user_id), {sid: now})
    await redis_client.zadd(_global_index_key(), {_member(user_id, sid): now})


async def delete_session(user_id: int, sid: str) -> None:
    """Drop one session: its tokens stop authenticating on the next request."""
    await redis_client.delete(_hash_key(user_id, sid), _owner_key(sid))
    await redis_client.zrem(_user_index_key(user_id), sid)
    await redis_client.zrem(_global_index_key(), _member(user_id, sid))


async def delete_all_sessions(user_id: int) -> int:
    """Drop every session of one user; returns how many were removed."""
    sids = await redis_client.zrange(_user_index_key(user_id), 0, -1)
    if sids:
        pipe = redis_client.pipeline()
        for sid in sids:
            pipe.delete(_hash_key(user_id, sid), _owner_key(sid))
            pipe.zrem(_global_index_key(), _member(user_id, sid))
        await pipe.execute()
    await redis_client.delete(_user_index_key(user_id))
    return len(sids)


async def session_owner(sid: str) -> int | None:
    """The user owning a session, or ``None`` when it no longer exists."""
    owner = await redis_client.get(_owner_key(sid))
    return int(owner) if owner else None


async def _hydrate(members: list[str]) -> list[dict[str, Any]]:
    """Turn ``{user_id}:{sid}`` index members into session records.

    Members whose hash is gone are expired sessions; drop them on the way.
    """
    if not members:
        return []
    pipe = redis_client.pipeline()
    parsed: list[tuple[int, str]] = []
    for member in members:
        user_id, _, sid = member.partition(":")
        parsed.append((int(user_id), sid))
        pipe.hgetall(_hash_key(int(user_id), sid))
    raw_sessions = await pipe.execute()

    sessions = []
    stale: list[str] = []
    for (user_id, sid), raw in zip(parsed, raw_sessions):
        if not raw:
            stale.append(_member(user_id, sid))
            continue
        sessions.append(_public(user_id, sid, raw))
    if stale:
        pipe = redis_client.pipeline()
        for member in stale:
            user_id, _, sid = member.partition(":")
            pipe.zrem(_global_index_key(), member)
            pipe.zrem(_user_index_key(int(user_id)), sid)
        await pipe.execute()
    return sessions


async def list_user_sessions(user_id: int) -> list[dict[str, Any]]:
    """Every live session of one user, most recently active first."""
    sids = await redis_client.zrevrange(_user_index_key(user_id), 0, -1)
    return await _hydrate([_member(user_id, sid) for sid in sids])


async def list_online_sessions(offset: int, limit: int) -> tuple[list[dict], int]:
    """One page of all live sessions, most recently active first.

    Returns:
        The sessions on this page and the number of indexed sessions.
    """
    members = await redis_client.zrevrange(
        _global_index_key(), offset, offset + limit - 1
    )
    return await _hydrate(members), await redis_client.zcard(_global_index_key())


def get_session_id(request: Request) -> str:
    """The ``sid`` of the token this request was authenticated with."""
    # Imported here: jwt imports this module for the session checks.
    from app.common.security.jwt import get_token, jwt_decode_claims

    sid = jwt_decode_claims(get_token(request)).get("sid")
    if not sid:
        raise TokenError(msg="Invalid token")
    return sid
