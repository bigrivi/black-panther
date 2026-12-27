"""CF-3: custom values on the write path."""

import asyncio

import pytest
from pydantic import BaseModel

from app.modules.custom_field.registry import custom_field_registry
from app.modules.custom_field.schema import (
    ARCHIVED,
    FORBIDDEN,
    INVALID_TYPE,
    REQUIRED,
    TOO_LARGE,
    UNKNOWN_KEY,
    CustomFieldValidationError,
)

pytestmark = pytest.mark.integration

EDITOR_PERMS = [
    "custom_field:create",
    "custom_field:list",
    "custom_field:edit",
    "toy:create",
    "toy:list",
    "toy:show",
    "toy:edit",
]


@pytest.fixture(autouse=True)
def _fresh_cache():
    custom_field_registry.invalidate("toy")
    yield
    custom_field_registry.invalidate("toy")


async def _editor(client, make_user, login) -> dict:
    await make_user("cf-writer", "cf-writer-pass-1", EDITOR_PERMS)
    response, headers = await login("cf-writer", "cf-writer-pass-1")
    assert response.status_code == 200, response.text
    return headers


async def _role_id(login_name: str = "cf-writer") -> int:
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.role.models import Role

    async with SessionLocal() as session:
        return await session.scalar(
            select(Role.id).where(Role.code == f"role-for-{login_name}")
        )


async def _position_id(name: str = "cf-position") -> int:
    from app.database.core import SessionLocal
    from app.modules.position.models import Position

    async with SessionLocal() as session:
        position = Position(name=name, code=name)
        session.add(position)
        await session.commit()
        return position.id


async def _define(client, headers, key: str, **overrides) -> dict:
    payload = {"entity": "toy", "key": key, "type": "text", "label": {"en": key}}
    payload.update(overrides)
    response = await client.post("/api/custom_field", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _create_toy(client, headers, position_id: int, custom_data):
    return await client.post(
        "/api/toy",
        headers=headers,
        json={
            "text1": "toy",
            "text2": "toy",
            "position_id": position_id,
            "details": [],
            "custom_data": custom_data,
        },
    )


async def _update_toy(client, headers, toy_id: int, custom_data):
    return await client.put(
        f"/api/toy/{toy_id}",
        headers=headers,
        json={"custom_data": custom_data},
    )


def _codes(response) -> dict[str, str]:
    errors = response.json()["data"]["errors"]
    return {error["field"]: error["type"] for error in errors}


async def test_create_applies_defaults_and_rejects_bad_values(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _define(client, headers, "title", required=True)
    await _define(client, headers, "color", default_value="blue")
    position_id = await _position_id()

    created = await _create_toy(client, headers, position_id, {"title": "Hello"})
    assert created.status_code == 200, created.text
    assert created.json()["data"]["custom_data"] == {
        "title": "Hello",
        "color": "blue",
    }

    missing = await _create_toy(client, headers, position_id, {})
    assert missing.status_code == 422, missing.text
    assert _codes(missing)["title"] == REQUIRED

    unknown = await _create_toy(client, headers, position_id, {"nope": "x"})
    assert unknown.status_code == 422, unknown.text
    assert _codes(unknown)["nope"] == UNKNOWN_KEY

    wrong_type = await _create_toy(client, headers, position_id, {"title": 12})
    assert wrong_type.status_code == 422, wrong_type.text
    assert _codes(wrong_type)["title"] == INVALID_TYPE


async def test_update_merges_and_null_removes(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _define(client, headers, "title", required=True)
    await _define(client, headers, "color")
    position_id = await _position_id()

    created = await _create_toy(
        client, headers, position_id, {"title": "Hello", "color": "red"}
    )
    assert created.status_code == 200, created.text
    toy_id = created.json()["data"]["id"]

    merged = await _update_toy(client, headers, toy_id, {"color": "green"})
    assert merged.status_code == 200, merged.text
    assert merged.json()["data"]["custom_data"] == {
        "title": "Hello",
        "color": "green",
    }

    removed = await _update_toy(client, headers, toy_id, {"color": None})
    assert removed.status_code == 200, removed.text
    assert removed.json()["data"]["custom_data"] == {"title": "Hello"}

    untouched = await client.put(
        f"/api/toy/{toy_id}", headers=headers, json={"text1": "renamed"}
    )
    assert untouched.status_code == 200, untouched.text
    assert untouched.json()["data"]["custom_data"] == {"title": "Hello"}

    cleared_required = await _update_toy(client, headers, toy_id, {"title": None})
    assert cleared_required.status_code == 422, cleared_required.text
    assert _codes(cleared_required)["title"] == REQUIRED


async def test_archived_and_forbidden_fields_cannot_be_written(
    client, make_user, login
):
    headers = await _editor(client, make_user, login)
    role_id = await _role_id()
    await _define(client, headers, "legacy")
    await _define(client, headers, "open")
    await _define(client, headers, "locked", write_roles=[role_id + 1000])
    position_id = await _position_id()

    created = await _create_toy(
        client, headers, position_id, {"legacy": "old", "open": "seed"}
    )
    assert created.status_code == 200, created.text
    toy_id = created.json()["data"]["id"]

    legacy = next(
        row
        for row in (await client.get("/api/custom_field", headers=headers)).json()[
            "data"
        ]
        if row["key"] == "legacy"
    )
    assert (
        await client.put(
            f"/api/custom_field/{legacy['id']}",
            headers=headers,
            json={"status": ARCHIVED},
        )
    ).status_code == 200

    against_archive = await _update_toy(client, headers, toy_id, {"legacy": "new"})
    assert against_archive.status_code == 422, against_archive.text
    assert _codes(against_archive)["legacy"] == ARCHIVED

    kept = await _update_toy(client, headers, toy_id, {"open": "changed"})
    assert kept.status_code == 200, kept.text

    blocked = await _update_toy(client, headers, toy_id, {"locked": "x"})
    assert blocked.status_code == 422, blocked.text
    assert _codes(blocked)["locked"] == FORBIDDEN


async def test_oversized_payload_is_rejected(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _define(client, headers, "long")
    position_id = await _position_id()

    response = await _create_toy(client, headers, position_id, {"long": "x" * 17000})
    assert response.status_code == 422, response.text
    assert response.json()["data"]["errors"][0]["type"] == TOO_LARGE


async def test_concurrent_updates_keep_both_keys(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _define(client, headers, "first")
    await _define(client, headers, "second")
    position_id = await _position_id()

    created = await _create_toy(
        client, headers, position_id, {"first": "1", "second": "1"}
    )
    assert created.status_code == 200, created.text
    toy_id = created.json()["data"]["id"]

    first, second = await asyncio.gather(
        _update_toy(client, headers, toy_id, {"first": "2"}),
        _update_toy(client, headers, toy_id, {"second": "2"}),
    )
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    detail = await client.get(f"/api/toy/{toy_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["custom_data"] == {
        "first": "2",
        "second": "2",
    }


class _Payload(BaseModel):
    custom_data: dict | None = None


async def test_entity_without_custom_fields_rejects_the_payload():
    from app.common.service.base import ServiceBase
    from app.modules.position.models import Position

    service = ServiceBase(Position)

    with pytest.raises(CustomFieldValidationError):
        await service.apply_custom_data(
            _Payload(custom_data={"anything": 1}), mode="create"
        )

    assert await service.apply_custom_data(_Payload(), mode="create") is None
