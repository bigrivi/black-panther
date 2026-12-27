from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.rate_limit import rate_limit
from app.exception import errors

from .service import search

router = APIRouter()
search_rate = rate_limit(20, 60, scope="global_search", per_user=True)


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
    q: str = Query(...),
    limit: int = Query(20, ge=1, le=50),
):
    """Search only modules the caller may list; logging never stores ``q``."""
    if len(q.strip()) < 2:
        raise errors.BadRequestError(msg="q must be at least 2 characters")
    return response_base.success(data=await search(q, request.user, limit))
