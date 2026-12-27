"""Request/response models for the import/export centre (P5-5)."""

from typing import Literal

from sqlmodel import SQLModel

#: Preview JSON files live under this storage prefix so retention can find them.
PREVIEW_PREFIX = "import-preview"


class ExportQuery(SQLModel):
    s: str | None = None
    sort: str | list[str] | None = None


class ExportRequest(SQLModel):
    format: Literal["xlsx", "csv"] = "xlsx"
    query: ExportQuery = ExportQuery()
    scope: Literal["filtered", "selected"] = "filtered"
    ids: list[int | str] | None = None
    columns: list[str] | None = None


class ExportTaskParams(SQLModel):
    module: str
    user_id: int | None = None
    format: Literal["xlsx", "csv"]
    s: str | None = None
    sort: list[str] | None = None
    ids: list[int | str] | None = None
    columns: list[str] | None = None


class ImportPreviewParams(SQLModel):
    module: str
    attachment_id: int


class ImportCommitParams(SQLModel):
    module: str
    preview_key: str
    owner_id: int
    mode: Literal["all_or_nothing", "skip_invalid"] = "skip_invalid"
    on_duplicate: Literal["error", "skip", "update"] = "error"


class ImportPreviewResult(SQLModel):
    total: int
    valid: int
    errors: list[dict]
    preview_key: str


class ImportCommitResult(SQLModel):
    created: int
    updated: int
    skipped: int
    failed: int
    report_key: str | None = None


__all__ = [
    "PREVIEW_PREFIX",
    "ExportQuery",
    "ExportRequest",
    "ExportTaskParams",
    "ImportCommitParams",
    "ImportCommitResult",
    "ImportPreviewParams",
    "ImportPreviewResult",
]
