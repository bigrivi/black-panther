from better_crud import get_action, get_feature
from fastapi import Depends, Request

from app.common.security.permission import ALLOW_AUTHENTICATED
from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import ForbiddenError, TokenError
from app.extensions import logger
from app.modules.user.models import CurrentUser


async def rbac(request: Request) -> None:
    if not request.auth.scopes:
        raise TokenError(error_code=ErrorCode.AUTH_NOT_AUTHENTICATED)
    current_user: CurrentUser = request.user
    permissions = current_user.permissions
    feature = get_feature(request)
    action = get_action(request)
    path_auth_perm = getattr(request.state, "permission", None)
    if not path_auth_perm and feature and action:
        path_auth_perm = f"{feature}:{action}"
    if not path_auth_perm:
        # Fail closed: a route guarded only by DependsRBAC declares no permission.
        logger.warning(
            f"RBAC denies {request.method} {request.url.path}: no permission declared"
        )
        raise ForbiddenError(error_code=ErrorCode.PERMISSION_DENIED)
    if path_auth_perm == ALLOW_AUTHENTICATED:
        return
    if path_auth_perm in set(settings.RBAC_PERMISSION_EXCLUDE):
        return
    if path_auth_perm not in permissions:
        raise ForbiddenError(error_code=ErrorCode.PERMISSION_DENIED)


DependsRBAC = Depends(rbac)
