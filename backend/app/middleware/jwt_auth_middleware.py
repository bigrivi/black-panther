from typing import Any

from fastapi import Request, Response
from fastapi.security.utils import get_authorization_scheme_param
from starlette.authentication import (
    AuthCredentials,
    AuthenticationBackend,
    AuthenticationError,
)
from starlette.requests import HTTPConnection

from app.common.response import BaseResponse
from app.common.security.jwt import jwt_authentication
from app.config.settings import settings
from app.exception.errors import TokenError
from app.extensions import logger
from app.modules.user.models import CurrentUser


class _AuthenticationError(AuthenticationError):
    def __init__(
        self,
        *,
        code: int = None,
        msg: str = None,
        error_code: str | None = None,
        headers: dict[str, Any] | None = None,
    ):
        self.code = code
        self.msg = msg
        self.error_code = error_code
        self.headers = headers


class JwtAuthMiddleware(AuthenticationBackend):
    @staticmethod
    def auth_exception_handler(
        conn: HTTPConnection, exc: _AuthenticationError
    ) -> Response:
        return BaseResponse(
            content={
                "code": exc.code,
                "msg": exc.msg,
                "error_code": exc.error_code,
                "data": None,
            },
            status_code=exc.code,
        )

    async def authenticate(
        self, request: Request
    ) -> tuple[AuthCredentials, CurrentUser] | None:
        # Public paths skip authentication even when a stale Bearer is present
        # (e.g. refreshing with an expired access token attached).
        if request.url.path in settings.AUTH_PUBLIC_PATHS:
            return

        token = request.headers.get("Authorization")
        if not token:
            return

        scheme, token = get_authorization_scheme_param(token)
        if scheme.lower() != "bearer":
            return
        if token.startswith(settings.PAT_TOKEN_PREFIX):
            return await self._authenticate_pat(request, token)
        try:
            user = await jwt_authentication(token)
        except TokenError as exc:
            raise _AuthenticationError(
                code=exc.code,
                msg=exc.detail,
                error_code=exc.error_code,
                headers=exc.headers,
            )
        except Exception as e:
            logger.error(e)
            raise _AuthenticationError(
                code=getattr(e, "code", 500),
                msg=getattr(e, "msg", "Internal Server Error"),
                error_code=getattr(e, "error_code", None),
            )
        return AuthCredentials(["authenticated"]), user

    @staticmethod
    async def _authenticate_pat(
        request: Request, token: str
    ) -> tuple[AuthCredentials, CurrentUser]:
        from app.modules.api_token.auth import pat_authentication

        try:
            user, token_row = await pat_authentication(token)
        except TokenError as exc:
            raise _AuthenticationError(
                code=exc.code,
                msg=exc.detail,
                error_code=exc.error_code,
                headers=exc.headers,
            )
        except Exception as e:
            logger.error(e)
            raise _AuthenticationError(
                code=getattr(e, "code", 500),
                msg=getattr(e, "msg", "Internal Server Error"),
                error_code=getattr(e, "error_code", None),
            )
        # Audit and operation logs distinguish an agent from a human acting
        # through the same account.
        request.state.actor_type = "agent"
        request.state.token_name = token_row.name
        return AuthCredentials(["authenticated"]), user
