"""Announcement endpoints: admin console plus per-user inbox."""

from fastapi import APIRouter, Body, Depends, Path, Request

from app.common.response import ResponseModel, response_base
from app.common.security import (
    AllowAuthenticated,
    DependsJwtAuth,
    DependsRBAC,
    RequestPermission,
)

from .models import AnnouncementCreate, AnnouncementPublic, AnnouncementUpdate
from .service import (
    create_announcement,
    delete_announcement,
    list_all,
    list_mine,
    mark_read,
    unread_count,
    update_announcement,
)

router = APIRouter()


@router.get(
    "/mine",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[list[AnnouncementPublic]],
)
async def my_announcements(request: Request):
    """Announcements visible to the caller, with read flags."""
    return response_base.success(data=await list_mine(request.user))


@router.get(
    "/unread_count",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def my_unread_count(request: Request):
    """How many visible announcements the caller has not opened."""
    return response_base.success(data={"count": await unread_count(request.user)})


@router.post(
    "/{announcement_id}/read",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def read_announcement(request: Request, announcement_id: int = Path(...)):
    """Mark one announcement as read (idempotent)."""
    await mark_read(request.user, announcement_id)
    return response_base.success(data={"read": True})


@router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("announcement:list")),
        DependsRBAC,
    ],
    response_model=ResponseModel[list[AnnouncementPublic]],
)
async def admin_list():
    """Every live announcement, for the admin console."""
    return response_base.success(data=await list_all())


@router.post(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("announcement:create")),
        DependsRBAC,
    ],
    response_model=ResponseModel[AnnouncementPublic],
)
async def admin_create(request: Request, payload: AnnouncementCreate = Body(...)):
    row = await create_announcement(request.user, payload)
    return response_base.success(data=AnnouncementPublic(**row.model_dump()))


@router.put(
    "/{announcement_id}",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("announcement:edit")),
        DependsRBAC,
    ],
    response_model=ResponseModel[AnnouncementPublic],
)
async def admin_update(
    announcement_id: int = Path(...), payload: AnnouncementUpdate = Body(...)
):
    row = await update_announcement(announcement_id, payload)
    return response_base.success(data=AnnouncementPublic(**row.model_dump()))


@router.delete(
    "/{announcement_id}",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("announcement:delete")),
        DependsRBAC,
    ],
    response_model=ResponseModel[dict],
)
async def admin_delete(announcement_id: int = Path(...)):
    await delete_announcement(announcement_id)
    return response_base.success(data={"deleted": True})
