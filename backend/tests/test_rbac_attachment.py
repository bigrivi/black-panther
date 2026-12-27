"""P0-8: RBAC fails closed; attachment download requires its permission."""

import pytest

pytestmark = pytest.mark.integration


async def _create_attachment() -> int:
    from app.database.core import SessionLocal
    from app.modules.attachment_file.models import AttachmentFile

    async with SessionLocal() as session:
        attachment = AttachmentFile(
            name="report.txt",
            size=3,
            extension="txt",
            mime_type="text/plain",
            path="missing/report.txt",
        )
        session.add(attachment)
        await session.commit()
        await session.refresh(attachment)
        return attachment.id


async def test_download_without_permission_is_forbidden(client, make_user, login):
    await make_user("no-attach", "no-attach-pass-1", ["toy:list"])
    _, headers = await login("no-attach", "no-attach-pass-1")
    attachment_id = await _create_attachment()

    response = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )
    assert response.status_code == 403


async def test_download_with_permission_passes_rbac(client, make_user, login):
    await make_user("with-attach", "with-attach-pass-1", ["attachment_file:download"])
    _, headers = await login("with-attach", "with-attach-pass-1")
    attachment_id = await _create_attachment()

    response = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )
    # RBAC passed; the file is absent on disk so the handler reports 404.
    assert response.status_code == 404


async def test_upload_without_permission_is_forbidden(client, make_user, login):
    await make_user("no-upload", "no-upload-pass-1", ["toy:list"])
    _, headers = await login("no-upload", "no-upload-pass-1")

    response = await client.post(
        "/api/attachment_file/upload",
        headers=headers,
        files={"file": ("a.txt", b"hi", "text/plain")},
    )
    assert response.status_code == 403


async def test_anonymous_download_is_rejected(client):
    attachment_id = await _create_attachment()
    response = await client.get(f"/api/attachment_file/{attachment_id}/download")
    assert response.status_code in (401, 403)


async def test_schema_route_requires_authentication(client):
    response = await client.get("/api/schema/toy")
    assert response.status_code in (401, 403)
