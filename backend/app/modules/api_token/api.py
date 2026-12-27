"""Administrator view of every personal access token (P4-12)."""

from fastapi import APIRouter, Depends, Path, Query

from app.common.response import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC, RequestPermission
from app.modules.api_token.models import ApiTokenPage
from app.modules.api_token.service import api_token_service, to_public

router = APIRouter()


@router.get(
    "",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("api_token:list")),
        DependsRBAC,
    ],
    response_model=ResponseModel[ApiTokenPage],
)
async def list_tokens(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
):
    """One page of every token, including revoked ones, newest first."""
    rows = await api_token_service.list_all_tokens()
    start = (page - 1) * size
    page_rows = rows[start : start + size]
    return response_base.success(
        data=ApiTokenPage(items=[to_public(row) for row in page_rows], total=len(rows))
    )


@router.delete(
    "/{token_id}",
    dependencies=[
        DependsJwtAuth,
        Depends(RequestPermission("api_token:revoke")),
        DependsRBAC,
    ],
)
async def revoke_token(
    token_id: int = Path(..., title="The token to revoke"),
):
    """Revoke any token, whoever it belongs to."""
    await api_token_service.revoke_by_id(token_id)
    return response_base.success()
