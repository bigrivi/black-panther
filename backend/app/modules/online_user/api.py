"""Administrator view of every live session (P4-3)."""

from fastapi import APIRouter, Depends, Path, Query

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission
from app.common.security.session import (
    delete_session,
    list_online_sessions,
    session_owner,
)
from app.exception import errors

from app.modules.auth.models import SessionPage, SessionPublic

router = APIRouter()


@router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("online_user:list")),
        DependsRBAC,
    ],
    response_model=ResponseModel[SessionPage],
)
async def list_online_users(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
):
    """One page of every live session, most recently active first."""
    sessions, total = await list_online_sessions((page - 1) * size, size)
    return response_base.success(
        data=SessionPage(
            items=[SessionPublic(**session) for session in sessions], total=total
        )
    )


@router.delete(
    "/{sid}",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("online_user:kick")),
        DependsRBAC,
    ],
)
async def kick_online_user(
    sid: str = Path(..., title="The session id to revoke"),
):
    """Force one device offline, whoever it belongs to."""
    user_id = await session_owner(sid)
    if user_id is None:
        raise errors.NotFoundError(msg="Session not found")
    await delete_session(user_id, sid)
    return response_base.success()
