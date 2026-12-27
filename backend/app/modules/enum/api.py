from better_crud import crud
from fastapi import APIRouter, Depends

from .models import EnumCreate, EnumPublic, EnumUpdate
from .service import EnumService

router = APIRouter()


@crud(
    router,
    feature="enum",
    dto={"create": EnumCreate, "update": EnumUpdate},
    serialize={"base": EnumPublic},
    query={"joins": {"items": {"select": True}}},
)
class EnumController:
    service: EnumService = Depends(EnumService)
