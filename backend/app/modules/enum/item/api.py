from better_crud import crud
from fastapi import APIRouter, Depends

from app.common.security.jwt import DependsJwtAuth
from app.common.security.rbac import DependsRBAC

from .models import EnumItemCreate, EnumItemPublic, EnumItemUpdate
from .service import EnumItemService

router = APIRouter()


@crud(
    router,
    feature="enum",
    dto={"create": EnumItemCreate, "update": EnumItemUpdate},
    serialize={"base": EnumItemPublic},
    routes={
        "exclude": ["get_many", "update_many"],
        "dependencies": [DependsJwtAuth, DependsRBAC],
        "create_one": {"action": "create-item"},
        "delete_many": {"action": "delete-item"},
        "get_one": {"action": "show-item"},
        "update_one": {"action": "edit-item"},
    },
    query={
        "soft_delete": True,
    },
    params={"enum_id": {"field": "enum_id", "type": "int"}},
)
class EnumItemController:
    service: EnumItemService = Depends(EnumItemService)
