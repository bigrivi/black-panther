from typing import Any

from fastapi import HTTPException, status
from starlette.background import BackgroundTask

from app.common.response.response_code import CustomErrorCode

from .codes import ErrorCode


class BaseExceptionMixin(Exception):
    """Application error carrying an HTTP status, a message and a code.

    ``error_code`` is the stable, translatable identifier (see
    ``app.exception.codes``); it is optional so unchanged call sites keep their
    current response shape.
    """

    code: int
    error_code: str | None = None

    def __init__(
        self,
        *,
        msg: str = None,
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        self.msg = msg
        self.data = data
        self.error_code = error_code
        self.background = background


class HTTPError(HTTPException):
    def __init__(
        self,
        *,
        code: int,
        msg: Any = None,
        error_code: str | None = None,
        headers: dict[str, Any] | None = None,
    ):
        super().__init__(status_code=code, detail=msg, headers=headers)
        self.error_code = error_code


class CustomError(BaseExceptionMixin):
    def __init__(
        self,
        *,
        error: CustomErrorCode,
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        self.code = error.code
        super().__init__(
            msg=error.msg,
            data=data,
            error_code=error_code,
            background=background,
        )


class BadRequestError(BaseExceptionMixin):
    code = status.HTTP_400_BAD_REQUEST

    def __init__(
        self,
        *,
        msg: str = "Bad Request",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class ForbiddenError(BaseExceptionMixin):
    code = status.HTTP_403_FORBIDDEN

    def __init__(
        self,
        *,
        msg: str = "Forbidden",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class NotFoundError(BaseExceptionMixin):
    code = status.HTTP_404_NOT_FOUND

    def __init__(
        self,
        *,
        msg: str = "Not Found",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class ServerError(BaseExceptionMixin):
    code = status.HTTP_500_INTERNAL_SERVER_ERROR

    def __init__(
        self,
        *,
        msg: str = "Internal Server Error",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class GatewayError(BaseExceptionMixin):
    code = status.HTTP_502_BAD_GATEWAY

    def __init__(
        self,
        *,
        msg: str = "Bad Gateway",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class AuthorizationError(BaseExceptionMixin):
    code = status.HTTP_401_UNAUTHORIZED

    def __init__(
        self,
        *,
        msg: str = "Unauthorized",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class TooManyRequestsError(BaseExceptionMixin):
    code = status.HTTP_429_TOO_MANY_REQUESTS

    def __init__(
        self,
        *,
        msg: str = "Too many requests",
        data: Any = None,
        error_code: str | None = None,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg, data=data, error_code=error_code, background=background
        )


class AccountLockError(BaseExceptionMixin):
    code = status.HTTP_401_UNAUTHORIZED

    def __init__(
        self,
        unlock_date: str,
        *,
        msg: str = "Permission Denied",
        error_code: str | None = ErrorCode.AUTH_ACCOUNT_LOCKED,
        background: BackgroundTask | None = None,
    ):
        super().__init__(
            msg=msg,
            data={"unlock_date": unlock_date},
            error_code=error_code,
            background=background,
        )


class TokenError(HTTPError):
    code = status.HTTP_401_UNAUTHORIZED

    def __init__(
        self,
        *,
        msg: str = "Not Authenticated",
        error_code: str | None = ErrorCode.AUTH_TOKEN_INVALID,
        headers: dict[str, Any] | None = None,
    ):
        super().__init__(
            code=self.code,
            msg=msg,
            error_code=error_code,
            headers=headers or {"WWW-Authenticate": "Bearer"},
        )
