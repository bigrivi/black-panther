"""Task queue endpoints (P5-2): own tasks, cancel, result download."""

from __future__ import annotations

import mimetypes
from collections.abc import Iterator

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import StreamingResponse

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.exception import errors
from app.extensions.file_storage import (
    content_disposition,
    get_storage,
    iter_chunks,
)

from .models import STATUS_SUCCEEDED, TaskListPublic, TaskPublic
from .service import TaskService

router = APIRouter()
service = TaskService()


@router.get(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[TaskListPublic],
)
async def list_tasks(
    request: Request,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
):
    """Tasks owned by the caller; ``task:list_all`` may read everyone's."""
    rows, total = await service.list_for_user(
        user=request.user, page=page, size=size, status=status
    )
    return response_base.success(
        data=TaskListPublic(
            items=[
                TaskPublic.model_validate(row, from_attributes=True) for row in rows
            ],
            total=total,
        )
    )


@router.get(
    "/{task_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[TaskPublic],
)
async def get_task(request: Request, task_id: int = Path(..., title="Task id")):
    """One task; someone else's task is reported as missing."""
    task = await service.get_for_user(task_id, user=request.user)
    return response_base.success(
        data=TaskPublic.model_validate(task, from_attributes=True)
    )


@router.post(
    "/{task_id}/cancel",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[TaskPublic],
)
async def cancel_task(request: Request, task_id: int = Path(..., title="Task id")):
    """Cooperative cancel; queued tasks are canceled immediately."""
    task = await service.cancel(task_id, user=request.user)
    return response_base.success(
        data=TaskPublic.model_validate(task, from_attributes=True)
    )


@router.get(
    "/{task_id}/result",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def download_result(request: Request, task_id: int = Path(..., title="Task id")):
    """Stream the result file; only its creator may download it."""
    task = await service.get(task_id)
    if task.created_by != getattr(request.user, "id", None):
        raise errors.NotFoundError(msg="Task not found")
    result = task.result or {}
    key = result.get("file_key")
    if task.status != STATUS_SUCCEEDED or not key:
        raise errors.NotFoundError(msg="Result file not found")

    storage = get_storage()
    if not storage.exists(key):
        raise errors.NotFoundError(msg="Result file expired")
    filename = result.get("file_name") or key.rsplit("/", 1)[-1]
    extension = result.get("extension") or ""
    media_type = mimetypes.guess_type(f"x.{extension}")[0] or "application/octet-stream"
    stream = storage.open(key)
    return StreamingResponse(
        _closing_chunks(stream),
        media_type=media_type,
        headers={"Content-Disposition": content_disposition(filename, inline=False)},
    )


def _closing_chunks(stream) -> Iterator[bytes]:
    try:
        yield from iter_chunks(stream)
    finally:
        stream.close()
