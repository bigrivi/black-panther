"""P0-6: disabled / soft-deleted users and disabled roles lose access immediately."""

import pytest

from app.extensions import redis_client

pytestmark = pytest.mark.integration


async def _me_status(client, headers):
    response = await client.get("/api/user/me", headers=headers)
    return response.status_code, (response.json().get("data") or {})


async def test_disabled_user_token_immediately_rejected(client, make_user, login):
    user = await make_user("victim", "victim-pass-123", ["toy:list"])
    login_response, headers = await login("victim", "victim-pass-123")
    assert login_response.status_code == 200

    # Disable the user behind the token (as the admin CRUD route would).
    from sqlmodel import col

    from app.database.core import SessionLocal

    async with SessionLocal() as session:
        db_user = await session.get(type(user), user.id)
        db_user.is_active = False
        session.add(db_user)
        await session.commit()

    # revoke_all_tokens ran via the service hook; even without it, the state
    # check must reject the token on the next request.
    status, _ = await _me_status(client, headers)
    assert status == 401


async def test_soft_deleted_user_token_immediately_rejected(client, make_user, login):
    user = await make_user("ghost", "ghost-pass-123", ["toy:list"])
    login_response, headers = await login("ghost", "ghost-pass-123")
    assert login_response.status_code == 200

    from app.database.core import SessionLocal
    from datetime import datetime

    async with SessionLocal() as session:
        db_user = await session.get(type(user), user.id)
        db_user.expiry_at = datetime.now()
        session.add(db_user)
        await session.commit()

    status, _ = await _me_status(client, headers)
    assert status == 401


async def test_disabled_role_permission_immediately_gone(client, make_user, login):
    user = await make_user("role-test", "role-pass-123", ["toy:list"])
    login_response, headers = await login("role-test", "role-pass-123")
    assert login_response.status_code == 200

    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.role.models import Role

    async with SessionLocal() as session:
        role = (
            await session.exec(select(Role).where(Role.code == f"role-for-role-test"))
        ).first()
        role.valid_state = False
        session.add(role)
        await session.commit()

    status, data = await _me_status(client, headers)
    assert status == 200
    assert "toy:list" not in data["permissions"]
