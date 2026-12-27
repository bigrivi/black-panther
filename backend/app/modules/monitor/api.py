"""Server and cache monitor endpoints."""

from fastapi import APIRouter, Depends

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission

from .service import cache_info, server_info

router = APIRouter()

_VIEW = [
    DependsJwtAuth,
    Depends(RequestPermission("monitor:view")),
    DependsRBAC,
]


@router.get("/server", dependencies=_VIEW, response_model=ResponseModel[dict])
async def get_server_info():
    """Host and process figures for the monitor page."""
    return response_base.success(data=server_info())


@router.get("/cache", dependencies=_VIEW, response_model=ResponseModel[dict])
async def get_cache_info():
    """Redis figures for the monitor page."""
    return response_base.success(data=await cache_info())
