from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Request

from app.common.response.response_schema import ResponseModel, response_base
from app.common.security.jwt import DependsJwtAuth
from app.common.security.rate_limit import rate_limit
from app.modules.operation_log.decorator import operation_log
from app.modules.operation_log.enums import OperationType

from .models import AuthLoginSuccessModel, TokenModel, UserLoginRequestModel
from .service import AuthService

router = APIRouter()


@router.post(
    "/login",
    dependencies=[Depends(rate_limit())],
)
@operation_log("用户登录", OperationType.LOGIN)
async def user_login(
    request: Request,
    login_model: UserLoginRequestModel,
    background_tasks: BackgroundTasks,
    auth_service: AuthService = Depends(AuthService),
) -> ResponseModel[AuthLoginSuccessModel]:
    data = await auth_service.login(
        request=request, login_model=login_model, background_tasks=background_tasks
    )
    return response_base.success(data=data)


@router.post("/logout", dependencies=[DependsJwtAuth])
@operation_log("用户登出", OperationType.LOGOUT)
async def user_logout(
    request: Request, auth_service: AuthService = Depends(AuthService)
):
    await auth_service.logout(request=request)


@router.post("/token/new", dependencies=[DependsJwtAuth])
async def create_new_token(
    request: Request,
    refresh_token: Annotated[str, Body(...)],
    auth_service: AuthService = Depends(AuthService),
) -> ResponseModel[TokenModel]:
    return response_base.success(
        data=await auth_service.new_token(refresh_token, request=request)
    )
