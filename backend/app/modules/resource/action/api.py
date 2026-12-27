from better_crud import crud
from fastapi import APIRouter, Depends

from app.common.security.jwt import DependsJwtAuth
from app.common.security.rbac import DependsRBAC

from .models import ActionCreate, ActionPublic, ActionUpdate
from .service import ActionService

router = APIRouter()


@crud(
    router,
    feature="resource",
    dto={"create": ActionCreate, "update": ActionUpdate},
    serialize={"base": ActionPublic},
    routes={
        "exclude": ["get_many", "update_many"],
        "dependencies": [DependsJwtAuth, DependsRBAC],
        "create_one": {"action": "create-action"},
        "delete_many": {"action": "delete-action"},
        "get_one": {"action": "show-action"},
        "update_one": {"action": "edit-action"},
    },
    query={
        "soft_delete": True,
    },
    params={"resource_id": {"field": "resource_id", "type": "int"}},
)
class ActionController:
    service: ActionService = Depends(ActionService)
