from typing import Literal

from better_crud import get_crud_routes
from fastapi import APIRouter, Path, Query, Request
from pydantic import BaseModel

from app.common.response.response_schema import ResponseModel, response_base
from app.utils.common import find

router = APIRouter()


@router.get("/{module}")
async def get_module_schema(
    request: Request,
    type_: Literal["list", "create", "edit"] = Query(None, alias="type"),
    module: str = Path(..., title="The ID of the item to get"),
) -> ResponseModel:
    crud_routes = get_crud_routes()
    module_route = find(crud_routes, lambda x: x[2].feature == module)
    if not module_route:
        return response_base.success(data=[])
    crud_options = module_route[2]
    schema_model: BaseModel = None
    if type_ == "create":
        schema_model = crud_options.dto.create
    elif type_ == "edit":
        schema_model = crud_options.dto.update
    else:
        schema_model = crud_options.serialize.get_many or crud_options.serialize.base
    json_schema = schema_model.model_json_schema()
    return response_base.success(data=json_schema)
