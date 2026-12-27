"""Menu CRUD plus the permission-filtered tree the sidebar consumes."""

from fastapi import APIRouter, Depends, Request

from better_crud import crud

from app.common.response import ResponseModel, response_base
from app.common.security import (
    AllowAuthenticated,
    DependsJwtAuth,
    DependsRBAC,
)

from .models import MenuCreate, MenuPublic, MenuUpdate
from .service import MenuService, get_menu_tree

router = APIRouter()
tree_router = APIRouter()


@tree_router.get(
    "/tree",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[list[dict]],
)
async def menu_tree(request: Request):
    """Nested visible menu for the current user (empty until seeded)."""
    return response_base.success(data=await get_menu_tree(request.user))


@crud(
    router,
    feature="menu",
    dto={"create": MenuCreate, "update": MenuUpdate},
    serialize={"base": MenuPublic},
)
class MenuController:
    service: MenuService = Depends(MenuService)
