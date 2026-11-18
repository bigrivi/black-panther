from functools import lru_cache
from typing import Literal

from better_crud import get_crud_routes
from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel

from app.common.response.response_schema import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC
from app.exception.errors import NotFoundError

router = APIRouter()

SCHEMA_PERMISSION_ACTIONS = {
    "list": "list",
    "create": "create",
    "edit": "edit",
}


@lru_cache(maxsize=1)
def get_crud_options_index() -> dict[str, object]:
    """Map feature name to its crud options; built once per process."""
    return {route[2].feature: route[2] for route in get_crud_routes()}


@lru_cache(maxsize=None)
def get_module_json_schema(module: str, type_: str | None) -> dict:
    """Build (and cache) the JSON schema of one module form/list payload."""
    crud_options = get_crud_options_index()[module]
    if type_ == "create":
        schema_model: BaseModel = crud_options.dto.create
    elif type_ == "edit":
        schema_model: BaseModel = crud_options.dto.update
    else:
        schema_model = crud_options.serialize.get_many or crud_options.serialize.base
    return schema_model.model_json_schema()


class ModulePermission:
    """Declare ``{module}:{action}`` as the permission of this request.

    The permission string depends on path/query params, so it cannot be a
    static ``RequestPermission``.
    """

    async def __call__(
        self,
        request: Request,
        module: str = Path(...),
        type_: Literal["list", "create", "edit"] = Query(None, alias="type"),
    ) -> None:
        action = SCHEMA_PERMISSION_ACTIONS[type_ or "list"]
        request.state.permission = f"{module}:{action}"


@router.get(
    "/{module}",
    dependencies=[DependsJwtAuth, Depends(ModulePermission()), DependsRBAC],
)
async def get_module_schema(
    request: Request,
    type_: Literal["list", "create", "edit"] = Query(None, alias="type"),
    module: str = Path(..., title="The ID of the item to get"),
) -> ResponseModel:
    if module not in get_crud_options_index():
        raise NotFoundError(msg=f"Unknown module: {module}")
    return response_base.success(data=get_module_json_schema(module, type_))
