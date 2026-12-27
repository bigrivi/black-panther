from functools import lru_cache
from typing import Literal

from better_crud import get_crud_routes
from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.common.response.response_schema import ResponseModel, response_base
from app.common.security import DependsJwtAuth, DependsRBAC
from app.common.security.sync import collect_declared_permissions
from app.config.settings import settings
from app.exception.errors import NotFoundError
from app.middleware.fastapi_sqlalchemy import db
from app.modules.resource.models import Resource

from .ui_schema import build_ui_schema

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
    """Legacy pydantic JSON Schema, kept for ``format=jsonschema`` clients."""
    crud_options = get_crud_options_index()[module]
    if type_ == "create":
        schema_model: BaseModel = crud_options.dto.create
    elif type_ == "edit":
        schema_model: BaseModel = crud_options.dto.update
    else:
        schema_model = crud_options.serialize.get_many or crud_options.serialize.base
    return schema_model.model_json_schema()


@lru_cache(maxsize=None)
def get_module_ui_schema(module: str, type_: str | None) -> dict:
    """Build (and cache) the UI schema contract of one module."""
    kind = type_ or "list"
    crud_options = get_crud_options_index()[module]
    if kind == "create":
        schema_model: BaseModel = crud_options.dto.create
    elif kind == "edit":
        schema_model: BaseModel = crud_options.dto.update
    else:
        schema_model = crud_options.serialize.get_many or crud_options.serialize.base
    return build_ui_schema(schema_model, kind, module)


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


@lru_cache(maxsize=1)
def get_module_features() -> frozenset[str]:
    """CRUD features declared by the registered routes; built once per process."""
    return frozenset(collect_declared_permissions())


async def get_module_index(request: Request) -> ResponseModel:
    """List the CRUD modules the current user may list.

    Modules with a handwritten frontend page (``SYSTEM_MODULES``) are excluded:
    the frontend already declares those as static resources.
    """
    permissions = set(request.user.permissions)
    # Only features with a CRUD schema can render a generated page; modules
    # that merely declare permissions (task queues, announcements) would
    # otherwise appear as broken business-menu entries.
    candidates = {
        feature
        for feature in get_module_features()
        if f"{feature}:list" in permissions
        and feature not in settings.SYSTEM_MODULES
        and feature in get_crud_options_index()
    }
    names = {}
    if candidates:
        rows = await db.session.execute(
            select(Resource.key, Resource.name).where(Resource.key.in_(candidates))
        )
        names = {key: name for key, name in rows}
    return response_base.success(
        data=[
            {"module": feature, "name": names.get(feature) or feature}
            for feature in sorted(candidates)
        ]
    )


@router.get(
    "/{module}",
    dependencies=[DependsJwtAuth, Depends(ModulePermission()), DependsRBAC],
)
async def get_module_schema(
    request: Request,
    type_: Literal["list", "create", "edit"] = Query(None, alias="type"),
    format_: Literal["ui", "jsonschema"] = Query("ui", alias="format"),
    module: str = Path(..., title="The ID of the item to get"),
) -> ResponseModel:
    if module not in get_crud_options_index():
        raise NotFoundError(msg=f"Unknown module: {module}")
    if format_ == "jsonschema":
        return response_base.success(data=get_module_json_schema(module, type_))
    return response_base.success(data=get_module_ui_schema(module, type_))
