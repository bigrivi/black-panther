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
    # Newest first unless the client asks for another order.
    query={"sort": [{"field": "operation_time", "sort": "DESC"}]},
)
class OperationLogController:
    service: OperationLogService = Depends(OperationLogService)
