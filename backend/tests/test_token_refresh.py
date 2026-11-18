"""P0-4: refresh token rotation, expiry handling, logout revocation."""

import pytest

from app.config.settings import settings
from app.extensions import redis_client

pytestmark = pytest.mark.integration


async def _refresh(client, refresh_token: str, access_token: str | None = None):
    payload = {"refresh_token": refresh_token}
    if access_token:
        payload["access_token"] = access_token
    return await client.post("/api/auth/token/new", json=payload)


async def test_refresh_rotates_and_revokes_old_pair(client, make_user, login):
    await make_user("refresher", "ref-pass-123", ["toy:list"])
    login_response, headers = await login("refresher", "ref-pass-123")
    old_access = headers["Authorization"].removeprefix("Bearer ")
    old_refresh = login_response.json()["data"]["refresh_token"]

    first = await _refresh(client, old_refresh, access_token=old_access)
    assert first.status_code == 200
    new_pair = first.json()["data"]
    assert new_pair["refresh_token"] != old_refresh
    assert new_pair["access_token"] != old_access

    # Old refresh is revoked: reuse must fail.
    reuse = await _refresh(client, old_refresh)
    assert reuse.status_code == 401

    # Old access is revoked as well.
    me_old = await client.get(
        "/api/user/me", headers={"Authorization": f"Bearer {old_access}"}
    )
    assert me_old.status_code == 401

    # The fresh pair works: refresh again and call /me with the new access.
    second = await _refresh(client, new_pair["refresh_token"])
    assert second.status_code == 200
    me_new = await client.get(
        "/api/user/me",
        headers={"Authorization": f"Bearer {second.json()['data']['access_token']}"},
    )
    assert me_new.status_code == 200


async def test_refresh_works_when_access_is_gone(client, make_user, login):
    await make_user("only-refresh", "only-pass-123", ["toy:list"])
    login_response, headers = await login("only-refresh", "only-pass-123")
    access = headers["Authorization"].removeprefix("Bearer ")
    refresh = login_response.json()["data"]["refresh_token"]

    # Simulate an expired/revoked access token by deleting its Redis key.
    from app.common.security.jwt import jwt_decode

    user_id = jwt_decode(refresh)
    await redis_client.delete(f"{settings.TOKEN_REDIS_PREFIX}:{user_id}:{access}")

    refreshed = await _refresh(client, refresh)
    assert refreshed.status_code == 200


async def test_logout_revokes_access_and_refresh(client, make_user, login):
    await make_user("outgoing", "out-pass-123", ["toy:list"])
    login_response, headers = await login("outgoing", "out-pass-123")
    access = headers["Authorization"].removeprefix("Bearer ")
    refresh = login_response.json()["data"]["refresh_token"]

    logout = await client.post(
        "/api/auth/logout", json={"refresh_token": refresh}, headers=headers
    )
    assert logout.status_code == 200

    me = await client.get("/api/user/me", headers=headers)
    assert me.status_code == 401
    refreshed = await _refresh(client, refresh)
    assert refreshed.status_code == 401


async def test_refresh_requires_valid_refresh_token(client):
    bad = await _refresh(client, "not-a-token")
    assert bad.status_code == 401
