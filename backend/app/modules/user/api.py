from better_crud import crud
from fastapi import APIRouter, Body, Depends, Path, Request

from app.common.response import ResponseModel, response_base
from app.common.security import (
    AllowAuthenticated,
    DependsJwtAuth,
    DependsRBAC,
    RequestPermission,
)
from app.common.security.jwt import verify_password
from app.config.settings import settings
from app.exception import errors
from app.modules.operation_log.decorator import crud_operation_log
from app.modules.operation_log.enums import OperationType

from .models import CurrentUser, UserCreate, UserPublic, UserUpdate
from .service import User, UserService

router = APIRouter()


@crud_operation_log(
    router,
    {
        "create_one": ("新建用户", OperationType.CREATE),
        "update_one": ("修改用户", OperationType.UPDATE),
        "delete_many": ("删除用户", OperationType.DELETE),
    },
    "/api/user",
)
@crud(
    router,
    feature="user",
    dto={"create": UserCreate, "update": UserUpdate},
    serialize={"base": UserPublic},
    query={
        "joins": {
            "roles": {"select": True, "join": True},
            "department": {"select": True, "join": True},
            "positions": {"select": True, "join": True},
            "gender": {"select": True, "join": False},
        }
    },
)
class UserController:
    service: UserService = Depends(UserService)

    @router.get(
        "/me",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
        response_model=ResponseModel[CurrentUser],
    )
    async def info(self, request: Request):
        return response_base.success(data=self.service.get_current_user())

    @router.post(
        "/reset_password",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    )
    async def reset_password(
        self,
        request: Request,
        new_pwd: str = Body(..., min_length=settings.PASSWORD_MIN_LENGTH),
        old_pwd: str = Body(..., min_length=settings.PASSWORD_MIN_LENGTH),
    ):
        current_user: User = await self.service.get_by_id(request.user.id)
        if verify_password(old_pwd, current_user.password):
            await self.service.update_password(request.user.id, new_pwd)
            return response_base.success()
        raise errors.BadRequestError(msg="The original password is incorrect")

    @router.put(
        "/{id}/update_password",
        dependencies=[
            DependsJwtAuth,
            Depends(RequestPermission("user:update_password")),
            DependsRBAC,
        ],
    )
    async def update_password(
        self,
        request: Request,
        id: int = Path(..., title="The ID of the item to get"),
        new_pwd: str = Body(..., min_length=settings.PASSWORD_MIN_LENGTH, embed=True),
    ):
        """
        update user password
        """
        await self.service.update_password(id, new_pwd)
        return response_base.success()
