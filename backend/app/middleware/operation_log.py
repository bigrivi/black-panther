import dataclasses
from asyncio import create_task
from datetime import datetime

from fastapi import Response
from starlette.authentication import UnauthenticatedUser
from starlette.datastructures import UploadFile
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from app.config.settings import settings
from app.extensions import logger
from app.modules.operation_log.decorator import (
    get_endpoint_log,
    get_route_log,
)
from app.modules.operation_log.enums import OperationType
from app.modules.operation_log.models import OperationLogCreate
from app.modules.operation_log.service import OperationLogService
from app.modules.user import get_current_user
from app.modules.user.models import User
from app.modules.user.service import UserService
from app.utils.request import get_request_ip, get_user_agent_info
from app.utils.trace_id import get_request_trace_id

LOGIN_PATH = f"{settings.FASTAPI_API_PATH}/auth/login"

MASK_VALUE = "***"
MAX_LOGGED_STRING_LENGTH = 2000
MAX_MASK_DEPTH = 10

# Keep task references so they are not garbage collected mid-flight.
_running_log_tasks: set = set()


def mask_operation_args(value, depth: int = 0):
    """Recursively mask sensitive keys and truncate oversized strings.

    Args:
        value: the parsed request payload (dict / list / scalar)
        depth: current recursion depth

    Returns:
        The masked copy; the input structure is not mutated.
    """
    if depth > MAX_MASK_DEPTH:
        return MASK_VALUE
    mask_keys = {key.lower() for key in settings.OPERA_LOG_MASK_KEYS}
    if isinstance(value, dict):
        return {
            key: (
                MASK_VALUE
                if str(key).lower() in mask_keys
                else mask_operation_args(item, depth + 1)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [mask_operation_args(item, depth + 1) for item in value]
    if isinstance(value, str) and len(value) > MAX_LOGGED_STRING_LENGTH:
        return value[:MAX_LOGGED_STRING_LENGTH] + "...<truncated>"
    return value


def resolve_operation_log(
    request: Request, summary: str
) -> tuple[str, OperationType | None]:
    """Resolve the business description and operation type of this request.

    Explicit declarations (see operation_log/decorator.py) take precedence; when
    absent, fall back to the endpoint summary so new endpoints still produce a
    non-empty log entry.
    """
    route = request.scope.get("route")
    if route is None:
        return summary, None
    declared = get_route_log(request.method, route.path) or get_endpoint_log(
        getattr(route, "endpoint", None)
    )
    if declared is None:
        return summary, None
    desc, operation_type = declared
    if callable(desc):
        desc = desc(request)
    return desc, operation_type


@dataclasses.dataclass
class RequestCallNext:
    code: str
    msg: str
    status: int
    err: Exception | None
    response: Response


class OperationLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        is_login = path == LOGIN_PATH

        if path in settings.OPERA_LOG_EXCLUDES or not path.startswith(
            f"{settings.FASTAPI_API_PATH}"
        ):
            return await call_next(request)
        if isinstance(request.user, UnauthenticatedUser) and not is_login:
            return await call_next(request)

        method = request.method
        args = mask_operation_args(await self.get_request_args(request))
        current_user = get_current_user()
        start_time = datetime.now()
        request_res = await self.execute_request(request, call_next)
        end_time = datetime.now()
        cost_time_ms = (end_time - start_time).total_seconds() * 1000.0

        _route = request.scope.get("route")
        summary = getattr(_route, "summary", None) or ""
        ua_info = get_user_agent_info(request)

        if is_login:
            current_user = await UserService().get_one(
                User.login_name == args.get("login_name")
            )
            # Never persist credentials
            args.pop("password", None)
            args.pop("captcha", None)

        operation_desc, operation_type = resolve_operation_log(request, summary)
        if is_login:
            operation_desc, operation_type = "用户登录", OperationType.LOGIN
        target = getattr(request.state, "operation_target", None)

        log_model = OperationLogCreate(
            trace_id=get_request_trace_id(request),
            user_id=current_user.id if current_user else None,
            user_name=current_user.user_name if current_user else None,
            actor_type=getattr(request.state, "actor_type", "human"),
            token_name=getattr(request.state, "token_name", None),
            method=method,
            title=summary,
            path=path,
            ip=get_request_ip(request),
            user_agent=ua_info.user_agent,
            os=ua_info.os,
            browser=ua_info.browser,
            device=ua_info.device,
            operation_desc=operation_desc,
            operation_type=operation_type,
            target=target,
            args=args,
            status=request_res.status,
            code=request_res.code,
            msg=request_res.msg,
            cost_time=cost_time_ms,
            operation_time=start_time,
        )
        task = create_task(OperationLogService.create(log_create=log_model))
        _running_log_tasks.add(task)
        task.add_done_callback(_running_log_tasks.discard)

        err = request_res.err
        if err:
            raise err from None

        return request_res.response

    async def execute_request(self, request: Request, call_next) -> RequestCallNext:
        code = 200
        msg = "Success"
        status = 1
        err = None
        response = None
        try:
            response = await call_next(request)
            code, msg = self.request_exception_handler(request, code, msg)
        except Exception as e:
            logger.error(f"Request exception: {e}")
            code = getattr(e, "code", None) or code
            msg = getattr(e, "msg", None) or msg
            status = 0
            err = e

        return RequestCallNext(
            code=str(code), msg=msg, status=status, err=err, response=response
        )

    @staticmethod
    def request_exception_handler(
        request: Request, code: int, msg: str
    ) -> tuple[str, str]:
        exception_states = [
            "__request_http_exception__",
            "__request_validation_exception__",
            "__request_pydantic_user_error__",
            "__request_assertion_error__",
            "__request_custom_exception__",
            "__request_all_unknown_exception__",
            "__request_cors_500_exception__",
        ]
        for state in exception_states:
            exception = getattr(request.state, state, None)
            if exception:
                code = exception.get("code")
                msg = exception.get("msg")
                logger.error(f"Request exception: {msg}")
                break
        return code, msg

    @staticmethod
    async def get_request_args(request: Request) -> dict:
        args = dict(request.query_params)
        args.update(request.path_params)
        body_data = await request.body()
        form_data = await request.form()
        if len(form_data) > 0:
            args.update(
                {
                    k: v.filename if isinstance(v, UploadFile) else v
                    for k, v in form_data.items()
                }
            )
        else:
            if body_data:
                try:
                    json_data = await request.json()
                except ValueError:
                    json_data = "<invalid json>"
                if not isinstance(json_data, dict):
                    json_data = {
                        f"{type(json_data)}_to_dict_data": json_data.decode("utf-8")
                        if isinstance(json_data, bytes)
                        else json_data
                    }
                args.update(json_data)
        return args
