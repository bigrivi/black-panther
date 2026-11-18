from better_crud import crud
from fastapi import APIRouter, Depends

from .models import OperationLogPublic
from .service import OperationLogService

router = APIRouter()


@crud(
    router,
    feature="operation_log",
    routes={
        "only": ["get_many"],
    },
    serialize={"base": OperationLogPublic},
)
class OperationLogController:
    service: OperationLogService = Depends(OperationLogService)
