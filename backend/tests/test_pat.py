"""P4-12: personal access tokens."""

import pytest

pytestmark = pytest.mark.integration


async def _create(client, headers, name="cli", **body) -> dict:
    response = await client.post(
        "/api/user/me/tokens", headers=headers, json={"name": name, **body}
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _audit_rows(**filters) -> list:
    from sqlalchemy import select

    from app.database.core import SessionLocal
    from app.modules.audit_log.models import AuditLog

    async with SessionLocal() as session:
        stmt = select(AuditLog).order_by(AuditLog.id)
        for key, value in filters.items():
            stmt = stmt.where(getattr(AuditLog, key) == value)
        return list(await session.scalars(stmt))


def _pat(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def test_plaintext_is_returned_once_and_never_again(client, make_user, login):
    await make_user("pat-owner", "pat-pass-123")
    _, headers = await login("pat-owner", "pat-pass-123")

    created = await _create(client, headers, name="build-bot")
    assert created["token"].startswith("bp_pat_")
    assert created["name"] == "build-bot"
    assert created["prefix"].startswith("bp_pat_")
    assert "token_hash" not in created

    listed = await client.get("/api/user/me/tokens", headers=headers)
    assert listed.status_code == 200, listed.text
    items = listed.json()["data"]["items"]
    assert len(items) == 1
    assert "token" not in items[0] and "token_hash" not in items[0]
    assert items[0]["prefix"] == created["prefix"]


async def test_pat_authenticates_with_the_owners_permissions(client, make_user, login):
    await make_user("pat-user", "pat-pass-123", ["toy:list"])
    _, headers = await login("pat-user", "pat-pass-123")
    token = (await _create(client, headers))["token"]

    me = await client.get("/api/user/me", headers=_pat(token))
    assert me.status_code == 200, me.text
    assert "toy:list" in me.json()["data"]["permissions"]


async def test_pat_writes_are_marked_as_agent_with_the_token_name(
    client, make_user, login
):
    user = await make_user("pat-audit", "pat-pass-123")
    _, headers = await login("pat-audit", "pat-pass-123")
    token = (await _create(client, headers, name="audit-bot"))["token"]

    updated = await client.put(
        "/api/user/profile", headers=_pat(token), json={"user_name": "Changed"}
    )
    assert updated.status_code == 200, updated.text

    rows = await _audit_rows(entity="user", entity_id=user.id, action="update")
    assert rows
    assert rows[-1].actor_type == "agent"
    assert rows[-1].token_name == "audit-bot"
    assert rows[-1].actor_id == user.id


async def test_expiry_is_enforced(client, make_user, login):
    await make_user("pat-expiry", "pat-pass-123")
    _, headers = await login("pat-expiry", "pat-pass-123")

    future = await _create(client, headers, expires_at="2999-01-01T00:00:00Z")
    past = await _create(client, headers, expires_at="2000-01-01T00:00:00Z")

    assert (
        await client.get("/api/user/me", headers=_pat(future["token"]))
    ).status_code == 200
    assert (
        await client.get("/api/user/me", headers=_pat(past["token"]))
    ).status_code == 401


async def test_revoked_token_stops_working_immediately(client, make_user, login):
    await make_user("pat-revoke", "pat-pass-123")
    _, headers = await login("pat-revoke", "pat-pass-123")
    created = await _create(client, headers)

    revoked = await client.delete(
        f"/api/user/me/tokens/{created['id']}", headers=headers
    )
    assert revoked.status_code == 200, revoked.text
    assert (
        await client.get("/api/user/me", headers=_pat(created["token"]))
    ).status_code == 401


async def test_a_user_cannot_revoke_someone_elses_token(client, make_user, login):
    await make_user("pat-first", "pat-pass-123")
    await make_user("pat-second", "pat-pass-123")
    _, first = await login("pat-first", "pat-pass-123")
    _, second = await login("pat-second", "pat-pass-123")
    created = await _create(client, first)

    response = await client.delete(
        f"/api/user/me/tokens/{created['id']}", headers=second
    )
    assert response.status_code == 404


async def test_disabling_the_user_invalidates_its_tokens(client, make_user, login):
    from app.common.security.user_cache import clear_user_cache
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    user = await make_user("pat-disabled", "pat-pass-123")
    _, headers = await login("pat-disabled", "pat-pass-123")
    token = (await _create(client, headers))["token"]

    async with SessionLocal() as session:
        row = await session.get(User, user.id)
        row.is_active = False
        session.add(row)
        await session.commit()
    await clear_user_cache([user.id])

    assert (await client.get("/api/user/me", headers=_pat(token))).status_code == 401


async def test_admin_can_list_and_revoke_any_token(client, make_user, login):
    await make_user("pat-admin", "pat-pass-123", ["api_token:list", "api_token:revoke"])
    await make_user("pat-target", "pat-pass-123")
    _, admin = await login("pat-admin", "pat-pass-123")
    _, target = await login("pat-target", "pat-pass-123")
    created = await _create(client, target, name="target-bot")

    listed = await client.get("/api/api_token", headers=admin)
    assert listed.status_code == 200, listed.text
    payload = listed.json()["data"]
    assert payload["total"] == 1
    assert payload["items"][0]["name"] == "target-bot"
    assert "token_hash" not in payload["items"][0]

    revoked = await client.delete(f"/api/api_token/{created['id']}", headers=admin)
    assert revoked.status_code == 200, revoked.text
    assert (
        await client.get("/api/user/me", headers=_pat(created["token"]))
    ).status_code == 401


async def test_listing_tokens_requires_the_admin_permission(client, make_user, login):
    await make_user("pat-nobody", "pat-pass-123", ["toy:list"])
    _, headers = await login("pat-nobody", "pat-pass-123")
    assert (await client.get("/api/api_token", headers=headers)).status_code == 403
