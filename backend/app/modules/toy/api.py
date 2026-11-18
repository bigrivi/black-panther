from better_crud import crud
from fastapi import APIRouter, Depends

from .models import ToyCreate, ToyPublic, ToyUpdate
from .service import ToyService

router = APIRouter()


@crud(
    router,
    feature="toy",
    dto={"create": ToyCreate, "update": ToyUpdate},
    serialize={"base": ToyPublic},
    query={
        "joins": {
            "department": {"select": True},
            "position": {"select": True},
            "details": {"select": True},
            "roles": {"select": True},
        }
    },
)
class ToyController:
    service: ToyService = Depends(ToyService)
