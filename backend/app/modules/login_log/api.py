from better_crud import crud
from fastapi import APIRouter, Depends

from .models import LoginLogPublic
from .service import LoginLogService

router = APIRouter()


@crud(
    router,
    feature="login_log",
    routes={
        "only": ["get_many"],
    },
    serialize={"base": LoginLogPublic},
    # Newest first unless the client asks for another order.
    query={"sort": [{"field": "login_time", "sort": "DESC"}]},
)
class LoginLogController:
    service: LoginLogService = Depends(LoginLogService)
