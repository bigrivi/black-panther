from better_crud import crud
from fastapi import APIRouter, Depends

from .models import PositionCreate, PositionPublic, PositionUpdate
from .service import PositionService

router = APIRouter()


@crud(
    router,
    feature="position",
    dto={"create": PositionCreate, "update": PositionUpdate},
    serialize={"base": PositionPublic},
)
class PostController:
    service: PositionService = Depends(PositionService)
