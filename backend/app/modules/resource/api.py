from better_crud import crud
from fastapi import APIRouter, Depends

from .models import ResourceCreate, ResourcePublic, ResourceUpdate
from .service import ResourceService

router = APIRouter()


@crud(
    router,
    feature="resource",
    dto={"create": ResourceCreate, "update": ResourceUpdate},
    serialize={"base": ResourcePublic},
    query={"joins": {"actions": {"select": True}}},
)
class ResourceController:
    service: ResourceService = Depends(ResourceService)
