"""CF-2: registry versioning, definition validation and value validation."""

from types import SimpleNamespace

import pytest

from app.modules.custom_field.registry import CustomFieldRegistry, custom_field_registry
from app.modules.custom_field.schema import (
    ARCHIVED,
    FORBIDDEN,
    INVALID_TYPE,
    REQUIRED,
    TOO_LARGE,
    UNKNOWN_KEY,
    CustomFieldError,
    CustomFieldValidationError,
)
from app.modules.custom_field.validation import has_custom_data, validate_values
from app.modules.custom_field.visibility import system_context, visible_keys

pytestmark = pytest.mark.integration

EDITOR_PERMS = ["custom_field:create", "custom_field:list", "custom_field:edit"]


@pytest.fixture(autouse=True)
def _fresh_cache():
    custom_field_registry.invalidate("toy")
    yield
    custom_field_registry.invalidate("toy")


async def _headers(login, make_user, name: str = "cf-editor"):
    await make_user(name, "cf-editor-pass-1", EDITOR_PERMS)
    response, headers = await login(name, "cf-editor-pass-1")
    assert response.status_code == 200, response.text
    return headers


async def _create_def(client, headers, key: str, **overrides) -> dict:
    payload = {"entity": "toy", "key": key, "type": "text", "label": {"en": key}}
    payload.update(overrides)
    response = await client.post("/api/custom_field", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _user(role_id: int | None = None):
    roles = [SimpleNamespace(id=role_id)] if role_id is not None else []
    return SimpleNamespace(roles=roles)


async def _errors(coro) -> list[dict]:
    with pytest.raises(CustomFieldValidationError) as caught:
        await coro
    return caught.value.data["errors"]


async def test_definition_requests_are_validated(client, make_user, login):
    headers = await _headers(login, make_user)

    bad_key = await client.post(
        "/api/custom_field",
        headers=headers,
        json={"entity": "toy", "key": "Bad", "type": "text", "label": {"en": "x"}},
    )
    assert bad_key.status_code == 422, bad_key.text
    assert bad_key.json()["data"]["errors"][0]["type"] == INVALID_TYPE

    bad_config = await client.post(
        "/api/custom_field",
        headers=headers,
        json={
            "entity": "toy",
            "key": "color",
            "type": "text",
            "label": {"en": "Color"},
            "config": {"pattern": "^a+$"},
        },
    )
    assert bad_config.status_code == 422, bad_config.text

    await _create_def(client, headers, "color")


async def test_two_registries_see_the_new_version(client, make_user, login):
    headers = await _headers(login, make_user)
    first = CustomFieldRegistry()
    second = CustomFieldRegistry()

    created = await _create_def(client, headers, "color", sort_order=1)
    version_before = await first.version("toy")
    before = await first.get_defs("toy")
    assert [(d.key, d.sort_order) for d in before] == [("color", 1)]

    updated = await client.put(
        f"/api/custom_field/{created['id']}",
        headers=headers,
        json={"sort_order": 5},
    )
    assert updated.status_code == 200, updated.text

    version_after = await second.version("toy")
    assert version_after > version_before
    assert [(d.key, d.sort_order) for d in await second.get_defs("toy")] == [
        ("color", 5)
    ]
    assert [(d.key, d.sort_order) for d in await first.get_defs("toy")] == [
        ("color", 5)
    ]


async def test_create_applies_defaults_and_requires_marked_fields(
    client, make_user, login
):
    headers = await _headers(login, make_user)
    await _create_def(client, headers, "title", required=True)
    await _create_def(client, headers, "color", default_value="blue")

    with system_context():
        errors = await _errors(validate_values("toy", {}, mode="create", user=None))
        assert errors[0]["type"] == REQUIRED

        created = await validate_values(
            "toy", {"title": "Hello"}, mode="create", user=None
        )
        assert created == {"title": "Hello", "color": "blue"}

        errors = await _errors(
            validate_values("toy", {"title": None}, mode="create", user=None)
        )
        assert errors[0]["type"] == REQUIRED


async def test_update_merges_and_null_removes(client, make_user, login):
    headers = await _headers(login, make_user)
    await _create_def(client, headers, "title", required=True)
    await _create_def(client, headers, "color")
    stored = {"title": "Hello", "color": "red"}

    with system_context():
        merged = await validate_values(
            "toy", {"color": "green"}, mode="update", user=None, existing=stored
        )
        assert merged == {"title": "Hello", "color": "green"}

        removed = await validate_values(
            "toy", {"color": None}, mode="update", user=None, existing=stored
        )
        assert removed == {"title": "Hello"}

        errors = await _errors(
            validate_values(
                "toy", {"title": None}, mode="update", user=None, existing=stored
            )
        )
        assert errors[0]["type"] == REQUIRED


async def test_unknown_archived_and_forbidden_keys(client, make_user, login):
    headers = await _headers(login, make_user)
    await _create_def(client, headers, "color")
    archived = await _create_def(client, headers, "legacy")
    await client.put(
        f"/api/custom_field/{archived['id']}",
        headers=headers,
        json={"status": "archived"},
    )
    guarded = await _create_def(client, headers, "secret", write_roles=[42])

    with system_context():
        errors = await _errors(
            validate_values("toy", {"nope": 1, "legacy": "x"}, mode="create", user=None)
        )
        accepted = await validate_values(
            "toy", {"secret": "s"}, mode="create", user=None
        )
    codes = {error["field"]: error["type"] for error in errors}
    assert codes["nope"] == UNKNOWN_KEY
    assert codes["legacy"] == ARCHIVED
    assert accepted == {"secret": "s"}

    with system_context():
        defs = await custom_field_registry.get_defs("toy")
    assert "legacy" not in {definition.key for definition in defs}
    assert guarded is not None


async def test_write_roles_gate_and_system_context_bypasses(client, make_user, login):
    headers = await _headers(login, make_user)
    await _create_def(client, headers, "secret", write_roles=[42])

    errors = await _errors(
        validate_values("toy", {"secret": "x"}, mode="create", user=_user(7))
    )
    assert errors[0]["type"] == FORBIDDEN

    allowed = await validate_values(
        "toy", {"secret": "x"}, mode="create", user=_user(42)
    )
    assert allowed == {"secret": "x"}

    with system_context():
        assert await visible_keys("toy", None, "write") == {"secret"}


async def test_payload_size_limit(client, make_user, login):
    headers = await _headers(login, make_user)
    await _create_def(client, headers, "long")

    with system_context():
        errors = await _errors(
            validate_values("toy", {"long": "x" * 17000}, mode="create", user=None)
        )
    assert errors[0]["type"] == TOO_LARGE


async def test_has_custom_data_detects_only_stored_values(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.position.models import Position
    from app.modules.toy.models import Toy

    async with SessionLocal() as session:
        position = Position(name="cf-position", code="cf-position")
        session.add(position)
        await session.flush()
        session.add(
            Toy(
                text1="t",
                text2="t",
                position_id=position.id,
                custom_data={"flag": True},
            )
        )
        await session.commit()

    assert await has_custom_data("toy", "flag") is True
    assert await has_custom_data("toy", "nope") is False


def test_schema_errors_are_ordinary_exceptions():
    error = CustomFieldError(INVALID_TYPE, "color", "bad")
    assert error.as_dict()["loc"] == ["custom_data", "color"]
