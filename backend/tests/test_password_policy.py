"""P0-10: password change flow, permission naming, password policy."""

import pytest

from app.common.security.permissions import CUSTOM_PERMISSION_VALUES

pytestmark = pytest.mark.integration


async def _me(client, headers):
    return await client.get("/api/user/me", headers=headers)


def test_custom_permissions_use_resource_colon_action():
    for value in CUSTOM_PERMISSION_VALUES:
        resource, _, action = value.partition(":")
        assert resource and action, f"Malformed permission {value!r}"
        assert "." not in value
        assert action == action.lower()


def test_unknown_permission_is_rejected_at_declaration_time():
    from app.common.security import RequestPermission

    with pytest.raises(ValueError):
        RequestPermission("role.add_user")


async def test_reset_password_changes_login_credentials(client, make_user, login):
    await make_user("pwd-user", "old-password-1", ["toy:list"])
    _, headers = await login("pwd-user", "old-password-1")

    response = await client.post(
        "/api/user/reset_password",
        headers=headers,
        json={"old_pwd": "old-password-1", "new_pwd": "new-password-2"},
    )
    assert response.status_code == 200

    old_login, _ = await login("pwd-user", "old-password-1")
    assert old_login.status_code != 200
    new_login, _ = await login("pwd-user", "new-password-2")
    assert new_login.status_code == 200


async def test_reset_password_rejects_wrong_old_password(client, make_user, login):
    await make_user("pwd-user2", "old-password-1", ["toy:list"])
    _, headers = await login("pwd-user2", "old-password-1")

    response = await client.post(
        "/api/user/reset_password",
        headers=headers,
        json={"old_pwd": "not-the-password", "new_pwd": "new-password-2"},
    )
    assert response.status_code == 400


async def test_reset_password_rejects_short_password(client, make_user, login):
    await make_user("pwd-user3", "old-password-1", ["toy:list"])
    _, headers = await login("pwd-user3", "old-password-1")

    response = await client.post(
        "/api/user/reset_password",
        headers=headers,
        json={"old_pwd": "old-password-1", "new_pwd": "short"},
    )
    assert response.status_code == 422


async def test_password_change_revokes_old_tokens(client, make_user, login):
    await make_user("pwd-user4", "old-password-1", ["toy:list"])
    _, headers = await login("pwd-user4", "old-password-1")

    response = await client.post(
        "/api/user/reset_password",
        headers=headers,
        json={"old_pwd": "old-password-1", "new_pwd": "new-password-2"},
    )
    assert response.status_code == 200

    assert (await _me(client, headers)).status_code == 401


async def test_update_password_records_modify_date(client, make_user, login):
    user = await make_user("pwd-admin", "admin-password-1", ["user:update_password"])
    _, headers = await login("pwd-admin", "admin-password-1")
    target = await make_user("pwd-target", "target-password-1", ["toy:list"])

    response = await client.put(
        f"/api/user/{target.id}/update_password",
        headers=headers,
        json={"new_pwd": "changed-password-3"},
    )
    assert response.status_code == 200

    from app.database.core import SessionLocal

    async with SessionLocal() as session:
        refreshed = await session.get(type(user), target.id)
        assert refreshed.last_pwd_modify_date is not None


async def test_user_create_rejects_short_password(client, make_user, login):
    await make_user("creator", "creator-password-1", ["user:create"])
    _, headers = await login("creator", "creator-password-1")

    response = await client.post(
        "/api/user",
        headers=headers,
        json={"login_name": "shorty", "user_name": "shorty", "password": "short"},
    )
    assert response.status_code == 422
