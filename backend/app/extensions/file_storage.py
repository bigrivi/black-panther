"""Storage backends for uploaded files (P4-4).

``AttachmentFile.path`` holds a *logical key* (``20261119/<uuid>.png``) that is
resolved against the configured backend, so the same row works against a local
folder or an S3 bucket. Keys are always generated here, never taken from the
client, and every read is checked to stay inside the storage root.
"""

import re
from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import BinaryIO
from urllib.parse import quote
from uuid import uuid4

from anyio import to_thread

from app.config.settings import settings

CHUNK_SIZE = 64 * 1024


class StorageError(Exception):
    """Raised when a key cannot be resolved inside the storage root."""


def iter_chunks(stream: BinaryIO, size: int = CHUNK_SIZE) -> Iterator[bytes]:
    """Yield the contents of ``stream`` in ``size`` byte chunks."""
    while chunk := stream.read(size):
        yield chunk


def safe_download_name(filename: str | None) -> str:
    """Strip any path and control characters from a client supplied name."""
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r'[\x00-\x1f\x7f"\\]', "_", name).strip()
    return name or "download"


def content_disposition(filename: str | None, *, inline: bool) -> str:
    """Build a ``Content-Disposition`` value that cannot break out of the header.

    Args:
        filename: The stored display name, possibly client supplied.
        inline: Render in the browser instead of forcing a download.

    Returns:
        A header value carrying an ASCII fallback plus the RFC 5987 form.
    """
    name = safe_download_name(filename)
    fallback = name.encode("ascii", "ignore").decode() or "download"
    kind = "inline" if inline else "attachment"
    return f"{kind}; filename=\"{fallback}\"; filename*=UTF-8''{quote(name, safe='')}"


class StorageBackend(ABC):
    """Where uploaded bytes live: a local folder or an S3-compatible bucket."""

    @abstractmethod
    async def save(self, data: bytes, extension: str, prefix: str = "") -> str:
        """Store ``data`` and return the generated logical key.

        Args:
            data: The file contents.
            extension: Lowercase extension without the dot.
            prefix: Optional folder prefix (``"import-preview/"``).

        Returns:
            The key to persist in ``AttachmentFile.path``.
        """

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Return a readable stream for ``key``.

        Raises:
            StorageError: When the key escapes the storage root.
            FileNotFoundError: When nothing is stored under ``key``.
        """

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Remove ``key``; a missing object is not an error."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Whether ``key`` is stored and readable."""

    @abstractmethod
    async def list(self, prefix: str) -> list[tuple[str, datetime]]:
        """Keys under ``prefix`` with their last-modified time.

        Args:
            prefix: Folder prefix, with or without a trailing slash.

        Returns:
            ``(key, modified)`` pairs; empty when nothing matches.
        """


class LocalStorage(StorageBackend):
    """Files under ``settings.ATTACHMENT_FILE_FOLDER``."""

    @property
    def root(self) -> Path:
        """The directory every key is resolved against."""
        return Path(settings.ATTACHMENT_FILE_FOLDER).resolve()

    def _resolve(self, key: str) -> Path:
        """Map a logical key to a path, refusing to leave the root.

        Absolute keys are accepted so rows written by an older version keep
        resolving, but only when they still point inside the root.

        Raises:
            StorageError: When the resolved path is outside the root.
        """
        candidate = Path(key)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        resolved = candidate.resolve()
        if resolved != self.root and self.root not in resolved.parents:
            raise StorageError(f"key escapes the storage root: {key!r}")
        return resolved

    async def save(self, data: bytes, extension: str, prefix: str = "") -> str:
        folder = prefix.strip("/")
        key = f"{folder + '/' if folder else ''}{datetime.now():%Y%m%d}/{uuid4().hex}.{extension}"
        target = self._resolve(key)
        await to_thread.run_sync(
            partial(target.parent.mkdir, parents=True, exist_ok=True)
        )
        await to_thread.run_sync(target.write_bytes, data)
        return key

    def open(self, key: str) -> BinaryIO:
        return self._resolve(key).open("rb")

    async def delete(self, key: str) -> None:
        await to_thread.run_sync(partial(self._resolve(key).unlink, missing_ok=True))

    def exists(self, key: str) -> bool:
        try:
            return self._resolve(key).is_file()
        except StorageError:
            return False

    async def list(self, prefix: str) -> list[tuple[str, datetime]]:
        folder = self._resolve(prefix.strip("/"))
        if not folder.is_dir():
            return []
        rows: list[tuple[str, datetime]] = []
        for path in folder.rglob("*"):
            if path.is_file():
                rows.append(
                    (
                        path.relative_to(self.root).as_posix(),
                        datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc),
                    )
                )
        return rows


class S3Storage(StorageBackend):
    """Objects in an S3-compatible bucket (AWS S3, MinIO, ...)."""

    def __init__(self) -> None:
        import boto3

        self._bucket = settings.S3_BUCKET
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL or None,
            region_name=settings.S3_REGION or None,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID or None,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY or None,
        )

    async def save(self, data: bytes, extension: str, prefix: str = "") -> str:
        folder = prefix.strip("/")
        key = f"{folder + '/' if folder else ''}{datetime.now():%Y%m%d}/{uuid4().hex}.{extension}"
        await to_thread.run_sync(
            partial(self._client.put_object, Bucket=self._bucket, Key=key, Body=data)
        )
        return key

    def open(self, key: str) -> BinaryIO:
        from botocore.exceptions import ClientError

        # shortcut: one blocking round trip per download; move to aioboto3 if
        # downloads ever compete with request throughput.
        try:
            return self._client.get_object(Bucket=self._bucket, Key=key)["Body"]
        except ClientError as exc:
            raise FileNotFoundError(key) from exc

    async def delete(self, key: str) -> None:
        await to_thread.run_sync(
            partial(self._client.delete_object, Bucket=self._bucket, Key=key)
        )

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError:
            return False
        return True

    async def list(self, prefix: str) -> list[tuple[str, datetime]]:
        folder = prefix.strip("/")
        folder = f"{folder}/" if folder else ""
        rows: list[tuple[str, datetime]] = []

        def _collect() -> None:
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._bucket, Prefix=folder):
                for item in page.get("Contents", []):
                    rows.append((item["Key"], item["LastModified"]))

        await to_thread.run_sync(_collect)
        return rows


_backends: dict[str, StorageBackend] = {}


def get_storage() -> StorageBackend:
    """The backend selected by ``settings.STORAGE_BACKEND``.

    Raises:
        RuntimeError: When ``s3`` is selected but unusable (boto3 missing or no
            bucket configured). Raised at startup so a misconfiguration cannot
            wait until the first upload.
    """
    name = settings.STORAGE_BACKEND
    if name not in _backends:
        if name != "s3":
            _backends[name] = LocalStorage()
        elif not settings.S3_BUCKET:
            raise RuntimeError("STORAGE_BACKEND=s3 requires S3_BUCKET to be set")
        else:
            try:
                _backends[name] = S3Storage()
            except ImportError as exc:
                raise RuntimeError(
                    "STORAGE_BACKEND=s3 requires boto3; install it with "
                    "`pip install -r requirements-s3.txt`"
                ) from exc
    return _backends[name]


def reset_storage() -> None:
    """Forget the cached backends (used by tests that switch backends)."""
    _backends.clear()
