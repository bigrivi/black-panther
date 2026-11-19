"""Session management: the caller's own devices (P4-3)."""

from fastapi import APIRouter, Depends, Path, Request

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.session import (
    delete_session,
    get_session_id,
    list_user_sessions,
)
from app.exception import errors

from app.modules.auth.models import SessionPublic

router = APIRouter()


@router.get(
    "/sessions",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[list[SessionPublic]],
)
async def my_sessions(request: Request):
    """Every live session of the caller, most recently active first.

    A plain list: the frontend data provider accepts arrays as well as pages.
    """
    current = get_session_id(request)
    sessions = await list_user_sessions(request.user.id)
    return response_base.success(
        data=[
            SessionPublic(**session, current=session["sid"] == current)
            for session in sessions
        ]
    )


@router.delete(
    "/sessions/{sid}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def kick_my_session(
    request: Request, sid: str = Path(..., title="The session id to revoke")
):
    """Log one of the caller's own devices out."""
    sessions = await list_user_sessions(request.user.id)
    if sid not in {session["sid"] for session in sessions}:
        # Another user's sid looks exactly like a missing one: no probing.
        raise errors.NotFoundError(msg="Session not found")
    await delete_session(request.user.id, sid)
    return response_base.success()
