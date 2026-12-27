"""P4-4: storage abstraction, upload hardening and the admin CRUD.

Every backend-dependent test runs twice: once against ``LocalStorage`` and once
against ``S3Storage`` backed by ``moto``. No real bucket is involved.
"""

import io
from contextlib import contextmanager

import pytest

pytestmark = pytest.mark.integration

S3_BUCKET = "attachment-test-bucket"


@contextmanager
def _s3(monkeypatch):
    """Run the block against a mocked S3 bucket selected as the backend."""
    from app.config.settings import settings
    from app.extensions.file_storage import reset_storage

    moto = pytest.importorskip("moto")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with moto.mock_aws():
        monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
        monkeypatch.setattr(settings, "S3_BUCKET", S3_BUCKET)
        monkeypatch.setattr(settings, "S3_REGION", "us-east-1")
        import boto3

        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket=S3_BUCKET)
        reset_storage()
        try:
            yield
        finally:
            reset_storage()


@pytest.fixture(params=["local", "s3"])
def storage(request, tmp_path, monkeypatch):
    """The backend under test, pointed at throwaway storage."""
    from app.config.settings import settings
    from app.extensions.file_storage import get_storage, reset_storage

    monkeypatch.setattr(settings, "ATTACHMENT_FILE_FOLDER", str(tmp_path))
    if request.param == "local":
        reset_storage()
        try:
            yield get_storage()
        finally:
            reset_storage()
        return
    with _s3(monkeypatch):
        yield get_storage()


@pytest.fixture
def folder(tmp_path, monkeypatch):
    """Point the local backend at ``tmp_path`` without touching S3."""
    from app.config.settings import settings
    from app.extensions.file_storage import reset_storage

    monkeypatch.setattr(settings, "ATTACHMENT_FILE_FOLDER", str(tmp_path))
    reset_storage()
    yield tmp_path
    reset_storage()


async def _create_attachment(**overrides) -> int:
    from app.database.core import SessionLocal
    from app.modules.attachment_file.models import AttachmentFile

    fields = {
        "name": "report.txt",
        "size": 3,
        "extension": "txt",
        "mime_type": "text/plain",
        "path": "20260101/missing.txt",
    }
    fields.update(overrides)
    async with SessionLocal() as session:
        attachment = AttachmentFile(**fields)
        session.add(attachment)
        await session.commit()
        await session.refresh(attachment)
        return attachment.id


# --- storage backends -------------------------------------------------------


async def test_save_open_delete_round_trip(storage):
    key = await storage.save(b"hello", "txt")

    assert not key.startswith("/"), "keys are logical, never absolute paths"
    assert key.endswith(".txt")
    assert storage.exists(key)
    with storage.open(key) as stream:
        assert stream.read() == b"hello"

    await storage.delete(key)
    assert not storage.exists(key)


async def test_save_generates_a_fresh_key_each_time(storage):
    first = await storage.save(b"same", "txt")
    second = await storage.save(b"same", "txt")

    assert first != second


async def test_delete_of_a_missing_key_is_not_an_error(storage):
    await storage.delete("20260101/never-written.txt")


async def test_missing_key_reports_absent(storage):
    assert not storage.exists("20260101/never-written.txt")
    with pytest.raises(FileNotFoundError):
        storage.open("20260101/never-written.txt")


def test_s3_without_a_bucket_fails_at_startup(monkeypatch):
    from app.config.settings import settings
    from app.extensions.file_storage import get_storage, reset_storage

    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "S3_BUCKET", "")
    reset_storage()
    try:
        with pytest.raises(RuntimeError, match="S3_BUCKET"):
            get_storage()
    finally:
        reset_storage()


def test_s3_without_boto3_fails_at_startup(monkeypatch):
    import sys

    from app.config.settings import settings
    from app.extensions.file_storage import get_storage, reset_storage

    monkeypatch.setitem(sys.modules, "boto3", None)
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "S3_BUCKET", "bucket")
    reset_storage()
    try:
        with pytest.raises(RuntimeError, match="requirements-s3"):
            get_storage()
    finally:
        reset_storage()


def test_local_backend_refuses_to_leave_the_root(folder):
    from app.extensions.file_storage import StorageError, LocalStorage

    backend = LocalStorage()
    for key in ("../../etc/passwd", "../outside.txt", "/etc/passwd"):
        with pytest.raises(StorageError):
            backend.open(key)


def test_local_backend_still_reads_absolute_paths_inside_the_root(folder):
    """Rows written before P4-4 stored an absolute path."""
    from app.extensions.file_storage import LocalStorage

    legacy = folder / "legacy" / "old.txt"
    legacy.parent.mkdir()
    legacy.write_bytes(b"old")

    backend = LocalStorage()
    assert backend.exists(str(legacy))
    with backend.open(str(legacy)) as stream:
        assert stream.read() == b"old"


# --- upload hardening -------------------------------------------------------


async def _upload(client, headers, filename, content, mime_type):
    return await client.post(
        "/api/attachment_file/upload",
        headers=headers,
        files={"file": (filename, content, mime_type)},
    )


async def _uploader(client, make_user, login):
    await make_user("uploader", "password-123", ["attachment_file:upload"])
    _, headers = await login("uploader", "password-123")
    return headers


async def test_upload_rejects_an_extension_outside_the_whitelist(
    client, make_user, login, folder
):
    headers = await _uploader(client, make_user, login)

    response = await _upload(client, headers, "payload.exe", b"MZ", "text/plain")

    assert response.status_code == 400, response.text
    assert list(folder.iterdir()) == []


async def test_upload_rejects_a_mime_type_outside_the_whitelist(
    client, make_user, login, folder
):
    headers = await _uploader(client, make_user, login)

    response = await _upload(client, headers, "page.txt", b"<script>", "text/html")

    assert response.status_code == 400, response.text
    assert list(folder.iterdir()) == []


async def test_upload_rejects_an_empty_file(client, make_user, login, folder):
    headers = await _uploader(client, make_user, login)

    response = await _upload(client, headers, "empty.txt", b"", "text/plain")

    assert response.status_code == 400, response.text


async def test_upload_rejects_a_file_over_the_size_limit(
    client, make_user, login, folder, monkeypatch
):
    from app.config.settings import settings

    monkeypatch.setattr(settings, "ATTACHMENT_UPLOAD_FILE_SIZE_LIMIT", 4)
    headers = await _uploader(client, make_user, login)

    response = await _upload(client, headers, "big.txt", b"12345", "text/plain")

    assert response.status_code == 400, response.text
    assert list(folder.iterdir()) == []


async def test_upload_stores_a_generated_key_inside_the_root(
    client, make_user, login, folder
):
    headers = await _uploader(client, make_user, login)

    response = await _upload(client, headers, "../../evil.txt", b"hi", "text/plain")

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["name"] == "evil.txt"
    assert not data["path"].startswith("/")
    stored = list(folder.rglob("*.txt"))
    assert len(stored) == 1
    assert stored[0].read_bytes() == b"hi"
    assert folder not in stored[0].parents[0].parents[1:]


# --- download hardening -----------------------------------------------------


async def test_html_attachment_is_forced_to_download(client, make_user, login, folder):
    """A stored HTML file must not run script on this origin."""
    await make_user("reader", "password-123", ["attachment_file:download"])
    _, headers = await login("reader", "password-123")
    (folder / "page.html").write_bytes(b"<script>alert(1)</script>")
    attachment_id = await _create_attachment(
        name="page.html", extension="html", mime_type="text/html", path="page.html"
    )

    response = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )

    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["x-content-type-options"] == "nosniff"


async def test_image_attachment_is_served_inline_with_a_quoted_name(
    client, make_user, login, folder
):
    await make_user("reader2", "password-123", ["attachment_file:download"])
    _, headers = await login("reader2", "password-123")
    (folder / "a.png").write_bytes(b"png")
    attachment_id = await _create_attachment(
        name='报"告.png', extension="png", mime_type="image/png", path="a.png"
    )

    response = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )

    assert response.status_code == 200, response.text
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("inline;")
    assert "filename*=UTF-8''" in disposition
    assert '"' not in disposition.split("filename*=")[1]


async def test_download_of_a_deleted_object_is_not_found(
    client, make_user, login, folder
):
    await make_user("reader3", "password-123", ["attachment_file:download"])
    _, headers = await login("reader3", "password-123")
    attachment_id = await _create_attachment(path="20260101/gone.txt")

    response = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )

    assert response.status_code == 404


# --- admin CRUD -------------------------------------------------------------


async def test_upload_download_delete_round_trip(client, make_user, login, storage):
    """The same API flow against both backends."""
    await make_user(
        "round-trip",
        "password-123",
        [
            "attachment_file:upload",
            "attachment_file:download",
            "attachment_file:delete",
            "attachment_file:list",
        ],
    )
    _, headers = await login("round-trip", "password-123")

    uploaded = await _upload(client, headers, "note.txt", b"hello", "text/plain")
    assert uploaded.status_code == 200, uploaded.text
    attachment_id = uploaded.json()["data"]["id"]

    downloaded = await client.get(
        f"/api/attachment_file/{attachment_id}/download", headers=headers
    )
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.content == b"hello"

    deleted = await client.delete(
        f"/api/attachment_file/{attachment_id}", headers=headers
    )
    assert deleted.status_code == 200, deleted.text
    assert not storage.exists(uploaded.json()["data"]["path"])


async def test_list_filters_by_name_type_author_and_usage(
    client, make_user, login, folder
):
    await make_user("admin-list", "password-123", ["attachment_file:list"])
    _, headers = await login("admin-list", "password-123")
    await _create_attachment()
    await _create_attachment(
        name="other.pdf", extension="pdf", mime_type="application/pdf"
    )
    await _create_attachment(name="mine.png", extension="png", mime_type="image/png")

    async def _names(search: str) -> list[str]:
        response = await client.get(
            "/api/attachment_file",
            headers=headers,
            params={"s": search, "size": 50},
        )
        assert response.status_code == 200, response.text
        return [item["name"] for item in response.json()["data"]]

    assert await _names('{"name": {"$cont": "report"}}') == ["report.txt"]
    assert await _names('{"extension": {"$eq": "pdf"}}') == ["other.pdf"]
    assert set(await _names('{"author_id": {"$isnull": true}}')) == {
        "report.txt",
        "other.pdf",
        "mine.png",
    }
    assert set(await _names('{"is_used": {"$eq": false}}')) == {
        "report.txt",
        "other.pdf",
        "mine.png",
    }


async def test_delete_removes_the_stored_object(client, make_user, login, folder):
    await make_user(
        "admin-delete",
        "password-123",
        ["attachment_file:delete", "attachment_file:list"],
    )
    _, headers = await login("admin-delete", "password-123")
    (folder / "gone.txt").write_bytes(b"bye")
    attachment_id = await _create_attachment(path="gone.txt")

    response = await client.delete(
        f"/api/attachment_file/{attachment_id}", headers=headers
    )

    assert response.status_code == 200, response.text
    assert not (folder / "gone.txt").exists()
    listing = await client.get("/api/attachment_file", headers=headers)
    assert listing.json()["data"] == []


async def test_delete_needs_the_delete_permission(client, make_user, login, folder):
    await make_user("no-delete", "password-123", ["attachment_file:list"])
    _, headers = await login("no-delete", "password-123")
    attachment_id = await _create_attachment()

    response = await client.delete(
        f"/api/attachment_file/{attachment_id}", headers=headers
    )

    assert response.status_code == 403


# --- unused-file cleanup ----------------------------------------------------


async def test_cleanup_deletes_expired_unused_files_from_the_backend(
    client, make_user, login, folder
):
    from datetime import datetime, timedelta

    from app.modules.attachment_file.service import attachment_file_service

    await make_user("cleaner", "password-123", [])
    await login("cleaner", "password-123")
    (folder / "stale.txt").write_bytes(b"old")
    await _create_attachment(
        path="stale.txt", created_at=datetime.now() - timedelta(days=400)
    )

    await attachment_file_service.clear_un_used_attachment()

    assert not (folder / "stale.txt").exists()


def test_content_disposition_keeps_the_header_on_one_line():
    from app.extensions.file_storage import content_disposition

    header = content_disposition("evil\r\nSet-Cookie: x=1.txt", inline=False)

    assert "\r" not in header and "\n" not in header
    assert header.startswith("attachment;")


def test_iter_chunks_splits_the_stream():
    from app.extensions.file_storage import iter_chunks

    assert list(iter_chunks(io.BytesIO(b"abcdef"), size=4)) == [b"abcd", b"ef"]
