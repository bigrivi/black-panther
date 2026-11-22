from better_crud.exceptions import InvalidFieldException
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from pydantic.errors import PydanticUserError
from starlette.exceptions import HTTPException
from uvicorn.protocols.http.h11_impl import STATUS_PHRASES

from app.common.response import BaseResponse
from app.common.response.response_code import CustomResponseCode, StandardResponseCode
from app.common.response.response_schema import CustomResponse, response_base
from app.common.schema import (
    CUSTOM_USAGE_ERROR_MESSAGES,
    CUSTOM_VALIDATION_ERROR_MESSAGES,
)
from app.config.settings import settings
from app.exception.errors import BaseExceptionMixin
from app.extensions import logger
from app.utils.trace_id import get_request_trace_id

DEBUG_MODE = settings.ENVIRONMENT in ["dev", "test"]


def _get_exception_code(status_code: int):
    try:
        STATUS_PHRASES[status_code]
    except Exception:
        code = StandardResponseCode.HTTP_400
    else:
        code = status_code
    return code


async def _validation_exception_handler(
    request: Request, e: RequestValidationError | ValidationError
):
    """
    Data validation exception handler

    :param e:
    :return:
    """
    logger.error(e)
    errors = []
    for error in e.errors():
        custom_message = CUSTOM_VALIDATION_ERROR_MESSAGES.get(error["type"])
        if custom_message:
            ctx = error.get("ctx")
            if not ctx:
                error["msg"] = custom_message
            else:
                error["msg"] = custom_message.format(**ctx)
                ctx_error = ctx.get("error")
                if ctx_error:
                    error["ctx"]["error"] = (
                        ctx_error.__str__().replace("'", '"')
                        if isinstance(ctx_error, Exception)
                        else None
                    )
        errors.append(error)
    error = errors[0]
    if error.get("type") == "json_invalid":
        message = "JSON parsing failed"
    else:
        error_input = error.get("input")
        field = str(error.get("loc")[-1])
        error_msg = error.get("msg")
        message = (
            f"{field} {error_msg}, input: {error_input}" if DEBUG_MODE else error_msg
        )
    msg = f"Invalid request parameters: {message}"
    data = {"errors": errors} if DEBUG_MODE else None
    content = {
        "code": StandardResponseCode.HTTP_422,
        "msg": msg,
        "data": data,
    }
    request.state.__request_validation_exception__ = (
        content  # Used to get exception information in middleware
    )
    content.update(trace_id=get_request_trace_id(request))
    return BaseResponse(status_code=422, content=content)


def register_exception(app: FastAPI):
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        res = response_base.fail(
            res=CustomResponse(code=exc.status_code, msg=exc.detail),
            error_code=getattr(exc, "error_code", None),
        )
        content = res.model_dump()
        request.state.__request_http_exception__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=_get_exception_code(exc.status_code),
            content=content,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def fastapi_validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        """
        FastAPI data validation exception handler

        :param request:
        :param exc:
        :return:
        """
        return await _validation_exception_handler(request, exc)

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(
        request: Request, exc: ValidationError
    ):
        """
        Pydantic data validation exception handler

        :param request:
        :param exc:
        :return:
        """
        return await _validation_exception_handler(request, exc)

    @app.exception_handler(PydanticUserError)
    async def pydantic_user_error_handler(request: Request, exc: PydanticUserError):
        """
        Pydantic user exception handler

        :param request:
        :param exc:
        :return:
        """
        logger.error(exc)
        content = {
            "code": StandardResponseCode.HTTP_500,
            "msg": CUSTOM_USAGE_ERROR_MESSAGES.get(exc.code),
            "data": None,
        }
        request.state.__request_pydantic_user_error__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=StandardResponseCode.HTTP_500,
            content=content,
        )

    @app.exception_handler(AssertionError)
    async def assertion_error_handler(request: Request, exc: AssertionError):
        """
        Assertion error handler

        :param request:
        :param exc:
        :return:
        """
        if DEBUG_MODE:
            content = {
                "code": StandardResponseCode.HTTP_500,
                "msg": str("".join(exc.args) if exc.args else exc.__doc__),
                "data": None,
            }
        else:
            res = response_base.fail(res=CustomResponseCode.HTTP_500)
            content = res.model_dump()
        request.state.__request_assertion_error__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=StandardResponseCode.HTTP_500,
            content=content,
        )

    @app.exception_handler(InvalidFieldException)
    async def invalid_field_exception_handler(
        request: Request, exc: InvalidFieldException
    ):
        """Reject filter/sort fields the entity does not expose."""
        content = {
            "code": StandardResponseCode.HTTP_400,
            "msg": str(exc),
            "error_code": None,
            "data": None,
        }
        request.state.__request_invalid_field_exception__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=StandardResponseCode.HTTP_400,
            content=content,
        )

    @app.exception_handler(BaseExceptionMixin)
    async def custom_exception_handler(request: Request, exc: BaseExceptionMixin):
        """
        Global custom exception handler

        :param request:
        :param exc:
        :return:
        """
        content = {
            "code": exc.code,
            "msg": str(exc.msg),
            "error_code": exc.error_code,
            "data": exc.data if exc.data else None,
        }
        request.state.__request_custom_exception__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=_get_exception_code(exc.code),
            content=content,
            background=exc.background,
        )

    @app.exception_handler(Exception)
    async def all_unknown_exception_handler(request: Request, exc: Exception):
        """
        Global unknown exception handler

        :param request:
        :param exc:
        :return:
        """
        if DEBUG_MODE:
            content = {
                "code": StandardResponseCode.HTTP_500,
                "msg": str(exc),
                "data": None,
            }
        else:
            res = response_base.fail(res=CustomResponseCode.HTTP_500)
            content = res.model_dump()
        request.state.__request_all_unknown_exception__ = content
        content.update(trace_id=get_request_trace_id(request))
        return BaseResponse(
            status_code=StandardResponseCode.HTTP_500,
            content=content,
        )
