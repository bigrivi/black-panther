"""Widget data endpoint (P5-8)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Request

from app.common.response import ResponseModel, response_base
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.common.security.rate_limit import rate_limit
from app.database.core import SessionLocal
from app.exception import errors

from .models import DashboardWidget
from .service import widget_data

router = APIRouter()
widget_rate = rate_limit(60, 60, scope="dashboard_widget_data", per_user=True)


@router.post(
    "/widget_data",
    dependencies=[
        DependsJwtAuth,
        Depends(AllowAuthenticated()),
        DependsRBAC,
        Depends(widget_rate),
    ],
    response_model=ResponseModel[dict],
)
async def widget_data_endpoint(
    request: Request,
    widget_id: int | None = Body(None, embed=True),
    config: dict | None = Body(None, embed=True),
):
    """Run a saved widget or a preview config as the current user."""
    if widget_id is None and config is None:
        raise errors.BadRequestError(msg="widget_id or config is required")
    if widget_id is not None:
        async with SessionLocal() as session:
            widget = await session.get(DashboardWidget, widget_id)
        if widget is None:
            raise errors.NotFoundError(msg="Widget not found")
        config = widget.config
    module = (config or {}).get("module")
    if not module:
        raise errors.BadRequestError(msg="config.module is required")
    return response_base.success(
        data=await widget_data(module, config or {}, request.user)
    )


store_router = APIRouter()


@store_router.get(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def list_dashboards_endpoint(request: Request):
    from .store import list_dashboards

    return response_base.success(data=await list_dashboards(request.user))


@store_router.post(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def create_dashboard_endpoint(request: Request, payload: dict = Body(...)):
    from .permissions import require
    from .store import save_dashboard

    require(request.user, "dashboard:create")
    dashboard_id = await save_dashboard(request.user, payload)
    return response_base.success(data={"id": dashboard_id})


@store_router.put(
    "/{dashboard_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def update_dashboard_endpoint(
    request: Request, dashboard_id: int, payload: dict = Body(...)
):
    from .permissions import require
    from .store import save_dashboard

    require(request.user, "dashboard:edit")
    await save_dashboard(request.user, payload, dashboard_id)
    return response_base.success(data={"id": dashboard_id})


@store_router.delete(
    "/{dashboard_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def delete_dashboard_endpoint(request: Request, dashboard_id: int):
    from .permissions import require
    from .store import delete_dashboard

    require(request.user, "dashboard:delete")
    await delete_dashboard(request.user, dashboard_id)
    return response_base.success(data={"deleted": True})
