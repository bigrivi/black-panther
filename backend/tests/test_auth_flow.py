"""End-to-end smoke test: create user -> login -> GET /api/user/me."""

import pytest

pytestmark = pytest.mark.integration


async def test_login_and_me(client, make_user, login):
    await make_user("alice", "alice-pass-123", ["toy:list"])

    login_response, headers = await login("alice", "alice-pass-123")
    assert login_response.status_code == 200
    body = login_response.json()
    assert body["data"]["access_token"]

    me_response = await client.get("/api/user/me", headers=headers)
    assert me_response.status_code == 200
    me = me_response.json()["data"]
    assert me["login_name"] == "alice"
    assert "toy:list" in me["permissions"]
    # The dashboard shows this, so /user/me must carry it (set during login).
    assert me["last_login_date"] is not None


async def test_wrong_password_rejected(client, make_user, login):
    await make_user("bob", "bob-pass-123", ["toy:list"])

    response, headers = await login("bob", "wrong-password")
    assert response.status_code != 200
    assert headers == {}


async def test_login_rejects_used_captcha(client, make_user, login):
    await make_user("carol", "carol-pass-123", ["toy:list"])

    first, _ = await login("carol", "carol-pass-123")
    assert first.status_code == 200

    # The captcha has been consumed by the first attempt: a second login with
    # the same uuid + captcha must fail even with correct credentials.
    second, _ = await login("carol", "carol-pass-123", seed=False)
    assert second.status_code == 400
    assert "expired" in second.json()["msg"].lower()


async def test_wrong_captcha_consumes_code(client, make_user, login):
    await make_user("dave", "dave-pass-123", ["toy:list"])

    bad, _ = await login("dave", "dave-pass-123", captcha="zzzz")
    assert bad.status_code == 400

    # The correct code is gone: it was consumed by the failed attempt.
    retry, _ = await login("dave", "dave-pass-123", seed=False)
    assert retry.status_code == 400
    assert "expired" in retry.json()["msg"].lower()
