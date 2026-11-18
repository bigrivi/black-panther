"""P1-2: the identity cache is used, and invalidated precisely."""

from contextlib import contextmanager

import pytest
from sqlalchemy import event

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _no_log_writes(monkeypatch):
    """Operation logs are written from a background task and would add queries."""
    from app.config.settings import settings

    monkeypatch.setattr(settings, "SYNC_LOG_TO_DB", False)


@contextmanager
def count_statements():
    """Collect every SQL statement issued through the app engine."""
    from app.database.core import engine

    statements: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", _record)
    try:
        yield statements
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", _record)


async def _me(client, headers) -> tuple[int, dict]:
    response = await client.get("/api/user/me", headers=headers)
    return response.status_code, response.json().get("data") or {}


async def _cached_user_id(user_id: int) -> str | None:
    from app.common.security.user_cache import user_cache_key
    from app.extensions import redis_client

    return await redis_client.get(user_cache_key(user_id))


async def _role(role_code: str):
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.role.models import Role

    async with SessionLocal() as session:
        return (await session.exec(select(Role).where(Role.code == role_code))).one()


async def _toy_resource():
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.resource.models import Resource

    async with SessionLocal() as session:
        return (await session.exec(select(Resource).where(Resource.key == "toy"))).one()


async def test_cached_request_issues_no_query(client, make_user, login):
    await make_user("cached", "cached-pass-123", ["toy:list"])
    _, headers = await login("cached", "cached-pass-123")
    assert (await _me(client, headers))[0] == 200

    with count_statements() as statements:
        status, data = await _me(client, headers)

    assert status == 200
    assert "toy:list" in data["permissions"]
    assert statements == []


async def test_role_permission_change_applies_to_next_request(client, make_user, login):
    await make_user("granted", "granted-pass-123", ["toy:list"])
    _, headers = await login("granted", "granted-pass-123")
    _, before = await _me(client, headers)
    assert "toy:create" not in before["permissions"]

    from app.database.core import SessionLocal
    from app.modules.resource.action.models import Action
    from app.modules.role.service import role_service

    async with SessionLocal() as session:
        action = Action(name="create", resource_id=(await _toy_resource()).id)
        session.add(action)
        await session.commit()
        action_id = action.id

    role = await _role("role-for-granted")
    from app.middleware.fastapi_sqlalchemy import db

    async with db():
        await role_service.add_role_actions(
            request=None, role_id=role.id, action_ids=[action_id]
        )

    status, after = await _me(client, headers)
    assert status == 200
    assert "toy:create" in after["permissions"]


async def test_cached_inactive_state_is_rejected(client, make_user, login):
    user = await make_user("warm", "warm-pass-123", ["toy:list"])
    _, headers = await login("warm", "warm-pass-123")
    assert (await _me(client, headers))[0] == 200

    # Simulate a cache entry written before the account was disabled: the state
    # check on the cached copy must reject it without touching the database.
    import json

    from app.common.security.user_cache import user_cache_key
    from app.extensions import redis_client

    cached = json.loads(await redis_client.get(user_cache_key(user.id)))
    cached["is_active"] = False
    await redis_client.set(user_cache_key(user.id), json.dumps(cached))

    status, _ = await _me(client, headers)
    assert status == 401
    assert await _cached_user_id(user.id) is None


async def test_disabling_a_user_clears_its_cache(client, make_user, login):
    from app.modules.user.models import UserUpdate
    from app.modules.user.service import user_service

    user = await make_user("off", "off-pass-123", ["toy:list"])
    _, headers = await login("off", "off-pass-123")
    assert (await _me(client, headers))[0] == 200

    await user_service.on_after_update(
        user,
        UserUpdate(
            login_name=user.login_name, user_name=user.user_name, is_active=False
        ),
    )

    assert await _cached_user_id(user.id) is None
    assert (await _me(client, headers))[0] == 401


async def test_role_update_and_delete_drop_member_cache(client, make_user, login):
    user = await make_user("member", "member-pass-123", ["toy:list"])
    _, headers = await login("member", "member-pass-123")
    assert (await _me(client, headers))[0] == 200
    assert await _cached_user_id(user.id) is not None

    from app.modules.role.service import role_service

    role = await _role("role-for-member")
    await role_service.on_after_update(role, model=None)
    assert await _cached_user_id(user.id) is None

    assert (await _me(client, headers))[0] == 200
    assert await _cached_user_id(user.id) is not None

    await role_service.on_after_delete([role])
    assert await _cached_user_id(user.id) is None


async def test_resource_and_action_hooks_drop_grantee_cache(client, make_user, login):
    user = await make_user("grantee", "grantee-pass-123", ["toy:list"])
    _, headers = await login("grantee", "grantee-pass-123")
    assert (await _me(client, headers))[0] == 200

    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.resource.action.models import Action
    from app.modules.resource.action.service import action_service
    from app.modules.resource.service import resource_service

    resource = await _toy_resource()
    async with SessionLocal() as session:
        granted = (
            await session.exec(
                select(Action).where(
                    Action.resource_id == resource.id, Action.name == "list"
                )
            )
        ).one()
        other = (
            await session.exec(
                select(Action).where(
                    Action.resource_id == resource.id, Action.name == "create"
                )
            )
        ).one()

    await resource_service.on_after_update(resource, model=None)
    assert await _cached_user_id(user.id) is None

    # An action nobody holds does not invalidate the user: invalidation is precise.
    await action_service.on_after_update(other, model=None)
    assert (await _me(client, headers))[0] == 200
    assert await _cached_user_id(user.id) is not None

    await action_service.on_after_update(granted, model=None)
    assert await _cached_user_id(user.id) is None
