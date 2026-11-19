"""P4-2: self-service profile, avatar ownership, and own login history."""

from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.integration


async def _create_attachment(author_id: int | None, mime_type: str) -> int:
    from app.database.core import SessionLocal
    from app.modules.attachment_file.models import AttachmentFile

    async with SessionLocal() as session:
        attachment = AttachmentFile(
            name="avatar.png",
            size=3,
            extension="png",
            mime_type=mime_type,
            path="missing/avatar.png",
            author_id=author_id,
        )
        session.add(attachment)
        await session.commit()
        await session.refresh(attachment)
        return attachment.id


async def _attachment_used(attachment_id: int) -> bool:
    from app.database.core import SessionLocal
    from app.modules.attachment_file.models import AttachmentFile

    async with SessionLocal() as session:
        attachment = await session.get(AttachmentFile, attachment_id)
        return bool(attachment.is_used)


async def _me(client, headers) -> dict:
    response = await client.get("/api/user/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def test_profile_update_ignores_privileged_fields(client, make_user, login):
    user = await make_user("profile-self", "password-123")
    _, headers = await login("profile-self", "password-123")

    response = await client.put(
        "/api/user/profile",
        headers=headers,
        json={
            "user_name": "Renamed",
            "phone": "13800000000",
            "is_superuser": True,
            "is_active": False,
            "roles": [1, 2],
            "valid_state": False,
            "department_id": 99,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["user_name"] == "Renamed"
    assert body["phone"] == "13800000000"

    me = await _me(client, headers)
    assert me["user_name"] == "Renamed"
    assert me["phone"] == "13800000000"
    # The rejected fields kept their stored values.
    assert me["is_superuser"] is False
    assert me["is_active"] is True
    assert me["department_id"] is None
    assert [role["id"] for role in me["roles"]] != [1, 2]
    assert user.is_superuser is False


async def test_avatar_must_be_an_image_the_caller_uploaded(client, make_user, login):
    user = await make_user("profile-avatar", "password-123")
    other = await make_user("profile-other", "password-123")
    _, headers = await login("profile-avatar", "password-123")

    foreign_id = await _create_attachment(other.id, "image/png")
    text_id = await _create_attachment(user.id, "text/plain")

    for attachment_id in (foreign_id, text_id, 10**9):
        response = await client.put(
            "/api/user/profile", headers=headers, json={"avatar_id": attachment_id}
        )
        assert response.status_code == 400, (attachment_id, response.text)

    own_id = await _create_attachment(user.id, "image/png")
    response = await client.put(
        "/api/user/profile", headers=headers, json={"avatar_id": own_id}
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["avatar_id"] == own_id
    assert await _attachment_used(own_id) is True


async def test_profile_requires_authentication(client):
    response = await client.get("/api/user/profile")
    assert response.status_code in (401, 403)


async def test_avatar_endpoint_serves_the_callers_own_avatar(
    client, make_user, login, tmp_path, monkeypatch
):
    """The header renders the avatar without ``attachment_file:download``."""
    from app.database.core import SessionLocal
    from app.extensions.file_storage import ATTACHMENT_FILE_STORE
    from app.modules.attachment_file.models import AttachmentFile

    monkeypatch.setattr(ATTACHMENT_FILE_STORE.handler, "base_path", str(tmp_path))
    (tmp_path / "avatar.png").write_bytes(b"png")

    user = await make_user("avatar-self", "password-123")
    _, headers = await login("avatar-self", "password-123")

    missing = await client.get("/api/user/me/avatar", headers=headers)
    assert missing.status_code == 404, missing.text

    async with SessionLocal() as session:
        attachment = AttachmentFile(
            name="avatar.png",
            size=3,
            extension="png",
            mime_type="image/png",
            path="avatar.png",
            author_id=user.id,
        )
        session.add(attachment)
        await session.commit()
        await session.refresh(attachment)
        attachment_id = attachment.id

    response = await client.put(
        "/api/user/profile", headers=headers, json={"avatar_id": attachment_id}
    )
    assert response.status_code == 200, response.text

    served = await client.get("/api/user/me/avatar", headers=headers)
    assert served.status_code == 200, served.text
    assert served.headers["content-type"] == "image/png"
    assert served.content == b"png"

    (tmp_path / "avatar.png").unlink()
    gone = await client.get("/api/user/me/avatar", headers=headers)
    assert gone.status_code == 404, gone.text


async def test_login_logs_only_return_the_callers_rows(client, make_user, login):
    from app.database.core import SessionLocal
    from app.modules.login_log.models import LoginLog

    await make_user("log-self", "password-123")
    other = await make_user("log-other", "password-123")
    response, headers = await login("log-self", "password-123")
    assert response.status_code == 200, response.text

    async with SessionLocal() as session:
        session.add(
            LoginLog(
                trace_id="other",
                user_name="somebody-else",
                user_id=other.id,
                ip="10.0.0.1",
                user_agent="pytest",
                login_time=datetime.now() - timedelta(minutes=5),
                status=1,
            )
        )
        await session.commit()

    response = await client.get("/api/user/me/login_logs", headers=headers)
    assert response.status_code == 200, response.text
    page = response.json()["data"]
    assert page["total"] == 1, page
    assert [item["user_name"] for item in page["items"]] == ["log-self"]


async def test_login_logs_need_no_list_permission(client, make_user, login):
    """The page is the caller's own data, so ``login_log:list`` is not required."""
    await make_user("log-noperm", "password-123", ["toy:list"])
    response, headers = await login("log-noperm", "password-123")
    assert response.status_code == 200, response.text

    own = await client.get("/api/user/me/login_logs", headers=headers)
    assert own.status_code == 200, own.text

    forbidden = await client.get("/api/login_log", headers=headers)
    assert forbidden.status_code == 403
