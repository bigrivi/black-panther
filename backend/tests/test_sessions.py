"""P4-3: sessions per device, self-service and administrator revocation."""

import pytest

pytestmark = pytest.mark.integration


async def _sessions(client, headers) -> list[dict]:
    response = await client.get("/api/auth/sessions", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _me_status(client, headers) -> int:
    return (await client.get("/api/user/me", headers=headers)).status_code


async def test_two_logins_are_two_sessions(client, make_user, login):
    await make_user("multi", "multi-pass-123", ["toy:list"])
    _, first = await login("multi", "multi-pass-123")
    _, second = await login("multi", "multi-pass-123")

    first_sessions = await _sessions(client, first)
    second_sessions = await _sessions(client, second)

    assert len(first_sessions) == 2
    assert {session["sid"] for session in first_sessions} == {
        session["sid"] for session in second_sessions
    }
    # Each device sees exactly its own session flagged as current.
    current_first = [s["sid"] for s in first_sessions if s["current"]]
    current_second = [s["sid"] for s in second_sessions if s["current"]]
    assert len(current_first) == 1 and len(current_second) == 1
    assert current_first != current_second
    assert all(session["ip"] for session in first_sessions)


async def test_kicking_one_session_leaves_the_other_alive(client, make_user, login):
    await make_user("kicker", "kicker-pass-123", ["toy:list"])
    _, first = await login("kicker", "kicker-pass-123")
    _, second = await login("kicker", "kicker-pass-123")

    sessions = await _sessions(client, first)
    current = next(s for s in sessions if s["current"])
    other = next(s for s in sessions if not s["current"])

    kicked = await client.delete(f"/api/auth/sessions/{other['sid']}", headers=first)
    assert kicked.status_code == 200, kicked.text

    # The other device is locked out, this one still works.
    assert await _me_status(client, second) == 401
    assert await _me_status(client, first) == 200
    remaining = await _sessions(client, first)
    assert [s["sid"] for s in remaining] == [current["sid"]]


async def test_refresh_keeps_the_session(client, make_user, login):
    await make_user("refresher2", "refresh-pass-123", ["toy:list"])
    response, headers = await login("refresher2", "refresh-pass-123")
    refresh_token = response.json()["data"]["refresh_token"]
    before = await _sessions(client, headers)

    refreshed = await client.post(
        "/api/auth/token/new", json={"refresh_token": refresh_token}
    )
    assert refreshed.status_code == 200, refreshed.text
    new_headers = {
        "Authorization": f"Bearer {refreshed.json()['data']['access_token']}"
    }

    after = await _sessions(client, new_headers)
    assert [s["sid"] for s in after] == [s["sid"] for s in before]


async def test_cannot_kick_another_users_session(client, make_user, login):
    await make_user("owner", "owner-pass-123", ["toy:list"])
    await make_user("intruder", "intruder-pass-123", ["toy:list"])
    _, owner_headers = await login("owner", "owner-pass-123")
    _, intruder_headers = await login("intruder", "intruder-pass-123")

    owner_sid = (await _sessions(client, owner_headers))[0]["sid"]
    attempt = await client.delete(
        f"/api/auth/sessions/{owner_sid}", headers=intruder_headers
    )

    assert attempt.status_code == 404, attempt.text
    assert await _me_status(client, owner_headers) == 200


async def test_password_change_drops_every_session(client, make_user, login):
    await make_user("rotator", "rotator-pass-123", ["toy:list"])
    _, first = await login("rotator", "rotator-pass-123")
    _, second = await login("rotator", "rotator-pass-123")

    changed = await client.post(
        "/api/user/reset_password",
        json={"old_pwd": "rotator-pass-123", "new_pwd": "rotator-pass-456"},
        headers=first,
    )
    assert changed.status_code == 200, changed.text

    assert await _me_status(client, first) == 401
    assert await _me_status(client, second) == 401


async def test_logout_ends_only_its_own_session(client, make_user, login):
    await make_user("leaver", "leaver-pass-123", ["toy:list"])
    response, first = await login("leaver", "leaver-pass-123")
    _, second = await login("leaver", "leaver-pass-123")

    logout = await client.post(
        "/api/auth/logout",
        json={"refresh_token": response.json()["data"]["refresh_token"]},
        headers=first,
    )
    assert logout.status_code == 200, logout.text

    assert await _me_status(client, first) == 401
    assert await _me_status(client, second) == 200


async def test_admin_lists_and_kicks_online_users(client, make_user, login):
    await make_user("watched", "watched-pass-123", ["toy:list"])
    await make_user(
        "admin",
        "admin-pass-123",
        ["online_user:list", "online_user:kick"],
    )
    _, watched_headers = await login("watched", "watched-pass-123")
    _, admin_headers = await login("admin", "admin-pass-123")

    listed = await client.get("/api/online_user", headers=admin_headers)
    assert listed.status_code == 200, listed.text
    page = listed.json()["data"]
    assert page["total"] >= 2
    watched = next(s for s in page["items"] if s["login_name"] == "watched")

    kicked = await client.delete(
        f"/api/online_user/{watched['sid']}", headers=admin_headers
    )
    assert kicked.status_code == 200, kicked.text
    assert await _me_status(client, watched_headers) == 401
    # The administrator is unaffected.
    assert await _me_status(client, admin_headers) == 200


async def test_online_user_requires_its_permissions(client, make_user, login):
    await make_user("plain", "plain-pass-123", ["toy:list"])
    _, headers = await login("plain", "plain-pass-123")

    assert (await client.get("/api/online_user", headers=headers)).status_code == 403
    assert (
        await client.delete("/api/online_user/whatever", headers=headers)
    ).status_code == 403
