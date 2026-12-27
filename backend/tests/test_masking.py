"""Sensitive field masking in responses (follow-up).

Unit tests pin the helper semantics; the integration test proves the user
list masks email/phone while the owner's own profile does not.
"""

from types import SimpleNamespace

import pytest
from sqlmodel import SQLModel

from app.common.model.field import Field
from app.common.response.masking import mask_entity, mask_sensitive_data
from app.middleware.request_context import use_request


class _Secret(SQLModel):
    id: int | None = None
    name: str = ""
    phone: str | None = Field(default=None, sensitive=True)


def _request(user_id: int | None):
    user = SimpleNamespace(id=user_id) if user_id is not None else None
    return SimpleNamespace(user=user)


def test_mask_entity_copies_and_masks():
    entity = _Secret(id=1, name="alice", phone="13800001111")
    masked = mask_entity(entity)
    assert masked.phone == "***"
    assert masked.name == "alice"
    assert entity.phone == "13800001111"


def test_mask_entity_skips_owner_and_plain_values():
    entity = _Secret(id=7, name="bob", phone="13900002222")
    with use_request(_request(7)):
        assert mask_entity(entity) is entity
    with use_request(_request(8)):
        assert mask_entity(entity).phone == "***"
    assert mask_sensitive_data([entity])[0].phone == "***"
    assert mask_sensitive_data({"phone": "keep"}) == {"phone": "keep"}


@pytest.mark.integration
async def test_user_list_masks_but_profile_does_not(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.user.models import User

    target = await make_user(
        "mask-target", "mask-target-pass", ["user:list", "user:show"]
    )
    async with SessionLocal() as session:
        row = await session.get(User, target.id)
        row.email = "target@example.com"
        row.phone = "13700003333"
        await session.commit()

    _, admin_headers = await login("mask-target", "mask-target-pass")

    listing = await client.get("/api/user", headers=admin_headers)
    assert listing.status_code == 200, listing.text
    items = listing.json()["data"]
    # Paginated payloads nest rows under items; plain lists are direct.
    rows = items["items"] if isinstance(items, dict) else items
    mine = [row for row in rows if row["login_name"] == "mask-target"]
    assert mine, listing.text
    # The owner reading the list still sees their own record unmasked.
    assert mine[0].get("phone") == "13700003333"

    await make_user("mask-other", "mask-other-pass", ["user:list"])
    _, other_headers = await login("mask-other", "mask-other-pass")
    listing = await client.get("/api/user", headers=other_headers)
    assert listing.status_code == 200, listing.text
    items = listing.json()["data"]
    rows = items["items"] if isinstance(items, dict) else items
    theirs = [row for row in rows if row["login_name"] == "mask-target"]
    assert theirs and theirs[0].get("phone") == "***", listing.text
    assert theirs[0].get("email") == "***"

    profile = await client.get("/api/user/me", headers=admin_headers)
    assert profile.status_code == 200, profile.text
    assert profile.json()["data"]["phone"] == "13700003333"
