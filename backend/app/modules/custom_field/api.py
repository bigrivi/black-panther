from better_crud import crud
from better_crud.enums import RoutesEnum
from fastapi import APIRouter, Depends

from .models import CustomFieldDefCreate, CustomFieldDefPublic, CustomFieldDefUpdate
from .service import CustomFieldDefService

router = APIRouter()


@crud(
    router,
    feature="custom_field",
    dto={"create": CustomFieldDefCreate, "update": CustomFieldDefUpdate},
    serialize={"base": CustomFieldDefPublic},
    # Fields are archived, never deleted; only single-row writes bump the
    # cache version. The decorator's routes merge is shallow, so the global
    # exclusion has to be repeated here.
    routes={
        "exclude": [
            RoutesEnum.create_many,
            RoutesEnum.delete_many,
            RoutesEnum.update_many,
        ]
    },
)
class CustomFieldController:
    service: CustomFieldDefService = Depends(CustomFieldDefService)
