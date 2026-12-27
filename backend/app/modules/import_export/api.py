"""Import/export endpoints (P5-5). Files are produced by background tasks."""

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter, Body, Depends, Path, Query, Request
from fastapi.responses import Response

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.rate_limit import repeat_submit
from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors
from app.extensions.file_storage import get_storage
from app.modules.attachment_file.models import AttachmentFile
from app.modules.task_queue.service import TaskService
from app.utils.datetime import now

from datetime import datetime, timedelta

from .columns import module_info
from .importer import parse, resolve_references, template_bytes, validate
from .models import (
    PREVIEW_PREFIX,
    ExportRequest,
    ImportCommitParams,
    ImportPreviewResult,
)

router = APIRouter()
import_commit_submit = repeat_submit(30, scope="import_commit_submit")
tasks = TaskService()


def _require(user, permission: str) -> None:
    if permission not in (getattr(user, "permissions", None) or []):
        raise errors.ForbiddenError(msg="Permission denied")


@router.post(
    "/export/{module}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def start_export(
    request: Request,
    module: str = Path(...),
    payload: ExportRequest = Body(...),
):
    """Queue an export of the current filter (or selected ids)."""
    info = module_info(module)
    _require(request.user, f"{module}:export")
    if payload.scope == "selected" and not payload.ids:
        raise errors.BadRequestError(msg="selected export needs ids")
    sort = payload.query.sort
    task = await tasks.enqueue(
        "export.module",
        {
            "module": module,
            "user_id": request.user.id,
            "format": payload.format,
            "s": payload.query.s,
            "sort": [sort] if isinstance(sort, str) else sort,
            "ids": payload.ids if payload.scope == "selected" else None,
            "columns": payload.columns,
        },
        created_by=request.user.id,
    )
    return response_base.success(
        data={"task_id": task.id, "module": module, "table": info.entity.__tablename__}
    )


@router.get(
    "/import/{module}/template",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def download_template(
    request: Request,
    module: str = Path(...),
    format: Literal["xlsx", "csv"] = Query("xlsx"),
):
    """Template with labels, a hidden key sheet and select hints (xlsx)."""
    module_info(module)
    _require(request.user, f"{module}:import")
    data = template_bytes(module, format)
    media = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if format == "xlsx"
        else "text/csv; charset=utf-8"
    )
    return Response(
        content=data,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="{module}-template.{format}"'
        },
    )


@router.post(
    "/import/{module}/preview",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[ImportPreviewResult],
)
async def preview_import(
    request: Request,
    module: str = Path(...),
    attachment_id: int = Body(..., embed=True),
):
    """Parse and validate an uploaded file without writing anything."""
    module_info(module)
    _require(request.user, f"{module}:import")
    async with SessionLocal() as session:
        attachment = await session.get(AttachmentFile, attachment_id)
    if attachment is None or attachment.author_id != request.user.id:
        raise errors.NotFoundError(msg="Attachment not found")
    if (attachment.extension or "").lower() not in {"xlsx", "csv"}:
        raise errors.BadRequestError(msg="only .xlsx and .csv are accepted")
    if (attachment.size or 0) > settings.IMPORT_MAX_FILE_MB * 1024 * 1024:
        raise errors.BadRequestError(
            msg=f"file is larger than {settings.IMPORT_MAX_FILE_MB} MB"
        )
    with get_storage().open(attachment.path) as stream:
        data = stream.read()

    rows = parse(data, attachment.name or attachment.path or "", module)
    rows, resolve_errors, failed = await resolve_references(module, rows)
    valid, row_errors = validate(module, rows, skip_rows=failed)
    row_errors = sorted(resolve_errors + row_errors, key=lambda item: item["row"])[:50]
    payload = {
        "owner_id": request.user.id,
        "module": module,
        "total": len(rows),
        "valid": valid,
        "errors": row_errors,
        "expires_at": (
            now() + timedelta(hours=settings.EXPORT_FILE_RETENTION_HOURS)
        ).isoformat(),
    }
    key = await get_storage().save(
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        "json",
        prefix=PREVIEW_PREFIX,
    )
    return response_base.success(
        data=ImportPreviewResult(
            total=len(rows),
            valid=len(valid),
            errors=row_errors,
            preview_key=key,
        )
    )


@router.post(
    "/import/{module}/commit",
    dependencies=[
        DependsJwtAuth,
        Depends(AllowAuthenticated()),
        DependsRBAC,
        Depends(import_commit_submit),
    ],
    response_model=ResponseModel[dict],
)
async def commit_import(
    request: Request,
    module: str = Path(...),
    payload: dict = Body(...),
):
    """Queue a commit for a preview owned by the caller."""
    module_info(module)
    _require(request.user, f"{module}:import")
    preview_key = payload.get("preview_id")
    if not preview_key:
        raise errors.BadRequestError(msg="preview_id is required")
    with get_storage().open(preview_key) as stream:
        preview = json.loads(stream.read())
    if preview.get("owner_id") != request.user.id:
        raise errors.NotFoundError(msg="Preview not found")
    if preview.get("module") != module:
        raise errors.BadRequestError(msg="preview belongs to another module")
    expires_at = preview.get("expires_at")
    if expires_at and datetime.fromisoformat(expires_at) < now():
        raise errors.BadRequestError(msg="preview expired, upload the file again")

    params = ImportCommitParams(
        module=module,
        preview_key=preview_key,
        owner_id=request.user.id,
        mode=payload.get("mode", "skip_invalid"),
        on_duplicate=payload.get("on_duplicate", "error"),
    )
    task = await tasks.enqueue(
        "import.module.commit",
        params.model_dump(mode="json"),
        created_by=request.user.id,
    )
    return response_base.success(data={"task_id": task.id})
