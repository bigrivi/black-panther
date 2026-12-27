"""Definition registry with a Redis backed version and a process cache (CF-2).

``get_defs`` is cached under ``(entity, version)``. The version lives in Redis
(``cf:ver:{entity}``) so every instance notices a definition change; the
``custom_field_entity_state`` row is the durable source used to refill Redis.
Definition writes call ``bump_version`` after their commit.
"""

from __future__ import annotations

from redis.exceptions import RedisError
from sqlmodel import select

from app.database.core import SessionLocal
from app.extensions import logger, redis_client

from .models import STATUS_ACTIVE, CustomFieldDef, CustomFieldEntityState

VERSION_KEY = "cf:ver:{}"


class CustomFieldRegistry:
    """In-process cache of definitions keyed by the shared version."""

    def __init__(self) -> None:
        self._cache: dict[tuple[str, int], list[CustomFieldDef]] = {}

    async def _db_version(self, entity: str) -> int:
        async with SessionLocal() as session:
            state = await session.get(CustomFieldEntityState, entity)
        return state.version if state else 0

    async def version(self, entity: str) -> int:
        """Current definition version, from Redis or the durable state row."""
        key = VERSION_KEY.format(entity)
        try:
            raw = await redis_client.get(key)
        except RedisError as exc:
            logger.warning(f"custom field version read failed: {exc}")
            return await self._db_version(entity)
        if raw is not None:
            return int(raw)
        version = await self._db_version(entity)
        try:
            await redis_client.set(key, version)
        except RedisError as exc:
            logger.warning(f"custom field version write failed: {exc}")
        return version

    async def get_defs(
        self, entity: str, include_archived: bool = False
    ) -> list[CustomFieldDef]:
        """Definitions for one entity, sorted; archived unless asked."""
        version = await self.version(entity)
        cached = self._cache.get((entity, version))
        if cached is None:
            async with SessionLocal() as session:
                statement = (
                    select(CustomFieldDef)
                    .where(
                        CustomFieldDef.entity == entity,
                        CustomFieldDef.expiry_at.is_(None),
                    )
                    .order_by(CustomFieldDef.sort_order, CustomFieldDef.id)
                )
                cached = list(await session.scalars(statement))
            self._cache = {
                key: value for key, value in self._cache.items() if key[0] != entity
            }
            self._cache[(entity, version)] = cached
        if include_archived:
            return list(cached)
        return [item for item in cached if item.status == STATUS_ACTIVE]

    def cached_defs(
        self, entity: str, include_archived: bool = False
    ) -> list[CustomFieldDef] | None:
        """Synchronously return the last loaded definitions, or ``None`` if cold.

        Query building is synchronous (the BetterCRUD hooks), so list paths
        preload the async registry first and then read the warm cache here.
        """
        for (cached_entity, _version), defs in self._cache.items():
            if cached_entity == entity:
                if include_archived:
                    return list(defs)
                return [item for item in defs if item.status == STATUS_ACTIVE]
        return None

    def invalidate(self, entity: str) -> None:
        """Drop every cached version for ``entity``."""
        self._cache = {
            key: value for key, value in self._cache.items() if key[0] != entity
        }

    async def refresh(self, entity: str) -> int:
        """Publish the durable version to Redis and drop the local cache."""
        version = await self._db_version(entity)
        try:
            await redis_client.set(VERSION_KEY.format(entity), version)
        except RedisError as exc:
            logger.warning(f"custom field version write failed: {exc}")
        self.invalidate(entity)
        return version


custom_field_registry = CustomFieldRegistry()


async def bump_version(entity: str) -> int:
    """Increment the durable version, then publish it and clear the cache.

    Call this only after the definition change has been committed.
    """
    async with SessionLocal() as session:
        state = await session.get(CustomFieldEntityState, entity)
        if state is None:
            state = CustomFieldEntityState(entity=entity, version=1)
            session.add(state)
        else:
            state.version += 1
        await session.commit()
        version = state.version
    await custom_field_registry.refresh(entity)
    return version
