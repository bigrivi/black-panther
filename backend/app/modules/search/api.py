from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.rate_limit import rate_limit

from .service import search

router = APIRouter()
search_rate = rate_limit(20, 60, scope="global_search")


@router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(AllowAuthenticated()),
        DependsRBAC,
        Depends(search_rate),
    ],
    response_model=ResponseModel[dict],
)
async def global_search(
    request: Request,
    q: str = Query(..., min_length=2),
    limit: int = Query(20, ge=1, le=50),
):
    """Search only modules the caller may list; logging never stores ``q``."""
    return response_base.success(data=await search(q, request.user, limit))
