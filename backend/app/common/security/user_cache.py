"""Redis cache of the authenticated identity (``CurrentUser``) per user.

``jwt_authentication`` reads this cache on every authenticated request, so any
change to a user, to its roles, or to the actions behind its permissions must
drop the affected keys. ``JWT_USER_REDIS_EXPIRE_SECONDS`` is only the safety net
for an invalidation that was missed.
"""

from collections.abc import Iterable

from sqlalchemy import select

from app.common.model.link import RoleActionLink
from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions.redis import redis_client
from app.modules.resource.action.models import Action
from app.modules.user.models import UserRoleLink


def user_cache_key(user_id: int) -> str:
    """Redis key holding the cached identity of one user."""
    return f"{settings.JWT_USER_REDIS_PREFIX}:{user_id}"


async def clear_user_cache(user_ids: Iterable[int]) -> None:
    """Drop the cached identity of the given users in one round trip."""
    keys = [user_cache_key(user_id) for user_id in set(user_ids) if user_id]
    if keys:
        await redis_client.delete(*keys)


async def _user_ids_for_roles(role_ids: Iterable[int]) -> list[int]:
    if not role_ids:
        return []
    async with SessionLocal() as session:
        return list(
            await session.scalars(
                select(UserRoleLink.user_id).where(UserRoleLink.role_id.in_(role_ids))
            )
        )


async def _user_ids_for_actions(action_ids: Iterable[int]) -> list[int]:
    if not action_ids:
        return []
    async with SessionLocal() as session:
        return list(
            await session.scalars(
                select(UserRoleLink.user_id)
                .join(RoleActionLink, RoleActionLink.role_id == UserRoleLink.role_id)
                .where(RoleActionLink.action_id.in_(action_ids))
            )
        )


async def clear_cache_for_roles(role_ids: Iterable[int]) -> None:
    """Invalidate every member of the given roles."""
    await clear_user_cache(await _user_ids_for_roles(set(role_ids)))


async def clear_cache_for_actions(action_ids: Iterable[int]) -> None:
    """Invalidate users whose roles grant any of the given actions."""
    await clear_user_cache(await _user_ids_for_actions(set(action_ids)))


async def clear_cache_for_resources(resource_ids: Iterable[int]) -> None:
    """Invalidate users whose roles grant any action of the given resources."""
    resource_ids = set(resource_ids)
    if not resource_ids:
        return
    async with SessionLocal() as session:
        action_ids = list(
            await session.scalars(
                select(Action.id).where(Action.resource_id.in_(resource_ids))
            )
        )
    await clear_user_cache(await _user_ids_for_actions(action_ids))
