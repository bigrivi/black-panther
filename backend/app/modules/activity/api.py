"""Record activity and comments (P5-7)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Path, Query, Request

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.rate_limit import rate_limit, repeat_submit
from app.config.settings import settings

from .models import CommentCreate, CommentUpdate
from .service import (
    create_comment,
    delete_comment,
    mentionable,
    timeline,
    update_comment,
)

router = APIRouter()

comment_rate = rate_limit(
    settings.COMMENT_RATE_PER_MINUTE, 60, scope="activity_comment", per_user=True
)
comment_submit = repeat_submit(10, scope="activity_comment_submit")


@router.put(
    "/comments/{comment_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def edit_comment(
    request: Request,
    comment_id: int = Path(...),
    payload: CommentUpdate = Body(...),
):
    """Author-only edit inside the configured window."""
    comment = await update_comment(comment_id, request.user, payload.body)
    return response_base.success(
        data={"id": comment.id, "edited_at": str(comment.edited_at)}
    )


@router.delete(
    "/comments/{comment_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def remove_comment(request: Request, comment_id: int = Path(...)):
    """Author or ``activity:moderate``; no cascade for replies."""
    await delete_comment(comment_id, request.user)
    return response_base.success(data={"deleted": True})


@router.get(
    "/{module}/{record_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def activity_timeline(
    request: Request,
    module: str = Path(...),
    record_id: int = Path(...),
    type: str = Query("all", pattern="^(all|changes|comments)$"),
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=50),
):
    """Merged audit changes and comments, newest first."""
    data = await timeline(
        module, record_id, request.user, kind=type, cursor=cursor, limit=limit
    )
    return response_base.success(data=data)


@router.post(
    "/{module}/{record_id}/comments",
    dependencies=[
        DependsJwtAuth,
        Depends(AllowAuthenticated()),
        DependsRBAC,
        Depends(comment_rate),
        Depends(comment_submit),
    ],
)
async def post_comment(
    request: Request,
    module: str = Path(...),
    record_id: int = Path(...),
    payload: CommentCreate = Body(...),
):
    """Plain-text comment; mentions are validated and filtered by permission."""
    comment = await create_comment(module, record_id, request.user, payload)
    ignored = [uid for uid in payload.mentions if uid not in comment.mentions]
    return response_base.success(
        data={
            "id": comment.id,
            "body": comment.body,
            "mentions": comment.mentions,
            "ignored_mentions": ignored,
        }
    )


@router.get(
    "/{module}/{record_id}/mentionable",
    dependencies=[
        DependsJwtAuth,
        Depends(AllowAuthenticated()),
        DependsRBAC,
        Depends(comment_rate),
    ],
    response_model=ResponseModel[list[dict]],
)
async def mentionable_users(
    request: Request,
    module: str = Path(...),
    record_id: int = Path(...),
    q: str = Query(..., min_length=1),
):
    """At most 10 users who may see this record (permission approximation)."""
    return response_base.success(
        data=await mentionable(module, record_id, request.user, q)
    )
