"""Only mapped columns and relationships may be used to filter or sort.

BetterCRUD's ``get_model_field`` falls back to ``getattr(entity, field)``, so a
caller holding only ``user:list`` could filter on ``password`` and turn the
hash into a character-by-character oracle.
"""

import json

import pytest

pytestmark = pytest.mark.integration


async def _password_of(user_id: int) -> str:
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    async with SessionLocal() as session:
        return (await session.get(User, user_id)).password


async def test_password_is_rejected_as_a_filter(client, make_user, login):
    victim = await make_user("deny-victim-filter", "victim-pass-123")
    await make_user("deny-attacker-filter", "attacker-pass-123", ["user:list"])
    stored = await _password_of(victim.id)

    response, headers = await login("deny-attacker-filter", "attacker-pass-123")
    assert response.status_code == 200, response.text

    probe = await client.get(
        "/api/user",
        headers=headers,
        params={"s": json.dumps({"password": {"$starts": stored[:30]}})},
    )

    assert probe.status_code == 400, probe.text
    assert "invalid field" in probe.json()["msg"]


async def test_password_is_rejected_as_a_sort(client, make_user, login):
    await make_user("deny-victim-sort", "victim-pass-123")
    await make_user("deny-attacker-sort", "attacker-pass-123", ["user:list"])

    response, headers = await login("deny-attacker-sort", "attacker-pass-123")
    assert response.status_code == 200, response.text

    probe = await client.get(
        "/api/user", headers=headers, params={"sort": "password,ASC"}
    )

    assert probe.status_code == 400, probe.text
    assert "invalid field" in probe.json()["msg"]


async def test_columns_relations_and_sort_keep_working(client, make_user, login):
    victim = await make_user("deny-victim-ok", "victim-pass-123")
    await make_user("deny-attacker-ok", "attacker-pass-123", ["user:list"])

    response, headers = await login("deny-attacker-ok", "attacker-pass-123")
    assert response.status_code == 200, response.text

    filtered = await client.get(
        "/api/user",
        headers=headers,
        params={"s": json.dumps({"login_name": {"$eq": "deny-victim-ok"}})},
    )
    assert filtered.status_code == 200, filtered.text
    assert [row["id"] for row in filtered.json()["data"]] == [victim.id]

    by_relation = await client.get(
        "/api/user",
        headers=headers,
        params={"s": json.dumps({"roles.name": {"$eq": "role-for-deny-victim-ok"}})},
    )
    assert by_relation.status_code == 200, by_relation.text
    assert [row["id"] for row in by_relation.json()["data"]] == [victim.id]

    sorted_by_relation = await client.get(
        "/api/user", headers=headers, params={"sort": "roles.name,ASC"}
    )
    assert sorted_by_relation.status_code == 200, sorted_by_relation.text


async def test_unmapped_attribute_is_rejected(client, make_user, login):
    await make_user("deny-attacker-attr", "attacker-pass-123", ["user:list"])

    response, headers = await login("deny-attacker-attr", "attacker-pass-123")
    assert response.status_code == 200, response.text

    probe = await client.get(
        "/api/user",
        headers=headers,
        params={"s": json.dumps({"get_profile": {"$eq": "x"}})},
    )

    assert probe.status_code == 400, probe.text
    assert "invalid field" in probe.json()["msg"]
