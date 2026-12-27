"""P4-14: stable error codes alongside the human message.

The frontend translates ``error_code`` and falls back to ``msg``, so every
assertion here pins both: the code that drives the translation and the message
older clients still read.
"""

import pytest

from app.exception.codes import ErrorCode

pytestmark = pytest.mark.integration


async def test_wrong_password_carries_a_stable_code(client, make_user, login):
    await make_user("code-known", "code-password-1", ["toy:list"])

    wrong_password, _ = await login("code-known", "not-the-password")
    unknown_user, _ = await login("code-nobody", "not-the-password")

    assert wrong_password.status_code == unknown_user.status_code == 400
    for response in (wrong_password, unknown_user):
        body = response.json()
        assert body["error_code"] == ErrorCode.AUTH_INVALID_CREDENTIALS
        # Compatibility: clients that only read ``msg`` keep working.
        assert "password" in body["msg"].lower()


async def test_locked_account_carries_its_own_code(client, make_user, login):
    from app.config.settings import settings
    from app.extensions import redis_client

    async def attempt(login_name: str, password: str):
        # The per-IP rate limit would otherwise mask the lockout behaviour.
        await redis_client.delete_prefix("rate_limit")
        return await login(login_name, password)

    await make_user("code-locked", "code-password-1", ["toy:list"])
    for _ in range(settings.MAX_ERROR_LOGIN_NUM):
        response, _ = await attempt("code-locked", "wrong-password")

    assert response.json()["error_code"] == ErrorCode.AUTH_ACCOUNT_LOCKED
    assert "locked" in response.json()["msg"].lower()


async def test_missing_permission_carries_permission_denied(client, make_user, login):
    await make_user("code-limited", "code-password-1", ["toy:list"])
    response, headers = await login("code-limited", "code-password-1")
    assert response.status_code == 200, response.text

    forbidden = await client.get("/api/role", headers=headers)

    assert forbidden.status_code == 403, forbidden.text
    body = forbidden.json()
    assert body["error_code"] == ErrorCode.PERMISSION_DENIED
    assert body["msg"]


async def test_missing_credentials_are_distinguishable(client):
    response = await client.get("/api/user/me")

    assert response.status_code == 401, response.text
    assert response.json()["error_code"] == ErrorCode.AUTH_NOT_AUTHENTICATED


async def test_successful_response_has_no_error_code(client, make_user, login):
    await make_user("code-ok", "code-password-1", ["toy:list"])
    _, headers = await login("code-ok", "code-password-1")

    response = await client.get("/api/user/me", headers=headers)

    assert response.status_code == 200, response.text
    assert response.json()["error_code"] is None
