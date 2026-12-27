from better_crud import Page, PageAlways, crud
from fastapi import APIRouter, Body, Depends, Path, Request
from fastapi.responses import StreamingResponse
from fastapi_pagination import pagination_ctx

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
from app.extensions.file_storage import get_storage, iter_chunks
from app.modules.login_log.models import LoginLog, LoginLogPublic
from app.modules.login_log.service import LoginLogService
from app.modules.api_token.models import (
    ApiTokenCreate,
    ApiTokenCreated,
    ApiTokenPage,
)
from app.modules.api_token.service import api_token_service, to_public
from app.modules.operation_log.decorator import crud_operation_log
from app.modules.operation_log.enums import OperationType

from .models import (
    CurrentUser,
    UserCreate,
    UserProfile,
    UserProfileUpdate,
    UserPublic,
    UserUpdate,
)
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

    @router.get(
        "/profile",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
        response_model=ResponseModel[UserProfile],
    )
    async def get_profile(self, request: Request):
        profile = await self.service.get_profile(request.user.id)
        return response_base.success(data=profile)

    @router.put(
        "/profile",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
        response_model=ResponseModel[UserProfile],
    )
    async def update_profile(self, request: Request, payload: UserProfileUpdate):
        profile = await self.service.update_profile(request.user.id, payload)
        return response_base.success(data=profile)

    @router.get(
        "/me/tokens",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
        response_model=ResponseModel[ApiTokenPage],
    )
    async def my_tokens(self, request: Request):
        """The caller's own live access tokens; the plaintext is never returned."""
        rows = await api_token_service.list_user_tokens(request.user.id)
        return response_base.success(
            data=ApiTokenPage(items=[to_public(row) for row in rows], total=len(rows))
        )

    @router.post(
        "/me/tokens",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
        response_model=ResponseModel[ApiTokenCreated],
    )
    async def create_my_token(self, request: Request, payload: ApiTokenCreate):
        """Create a token. This is the only response that contains the token."""
        token, plaintext = await api_token_service.create_token(
            request.user.id, payload
        )
        return response_base.success(
            data=ApiTokenCreated(**to_public(token).model_dump(), token=plaintext)
        )

    @router.delete(
        "/me/tokens/{token_id}",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    )
    async def revoke_my_token(
        self,
        request: Request,
        token_id: int = Path(..., title="The token to revoke"),
    ):
        """Revoke one of the caller's own tokens."""
        await api_token_service.revoke_user_token(request.user.id, token_id)
        return response_base.success()

    @router.get(
        "/me/login_logs",
        dependencies=[
            DependsJwtAuth,
            Depends(AllowAuthenticated()),
            DependsRBAC,
            Depends(pagination_ctx(PageAlways)),
        ],
        response_model=ResponseModel[Page[LoginLogPublic]],
    )
    async def my_login_logs(
        self,
        request: Request,
        login_log_service: LoginLogService = Depends(LoginLogService),
    ):
        """The caller's own login history, newest first."""
        page = await login_log_service.get_paginated_list(
            [LoginLog.user_id == request.user.id],
            sorts=[{"field": "login_time", "sort": "DESC"}],
        )
        return response_base.success(data=page)

    @router.get(
        "/me/avatar",
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    )
    async def my_avatar(self, request: Request):
        """The caller's own avatar image.

        Readable without ``attachment_file:download`` so the header can render
        it for every signed-in user.
        """
        attachment = await self.service.get_avatar(request.user.id)
        if attachment is None or not attachment.path:
            raise errors.NotFoundError(msg="No avatar")
        storage = get_storage()
        if not storage.exists(attachment.path):
            raise errors.NotFoundError(msg="Avatar file is missing")
        return StreamingResponse(
            iter_chunks(storage.open(attachment.path)),
            media_type=attachment.mime_type,
        )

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
