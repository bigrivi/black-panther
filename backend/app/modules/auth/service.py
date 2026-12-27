from datetime import datetime

from fastapi import BackgroundTasks, Request
from starlette.background import BackgroundTask

from app.common.security.jwt import (
    create_access_token,
    create_new_token,
    create_refresh_token,
    get_hashed_password,
    get_token,
    jwt_decode_claims,
    verify_password,
)
from app.common.security.session import (
    create_session,
    delete_session,
    session_exists,
)
from app.common.security.user_cache import clear_user_cache
from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import (
    AccountLockError,
    AuthorizationError,
    BadRequestError,
    TokenError,
)
from app.extensions import logger, redis_client
from app.middleware.fastapi_sqlalchemy import db
from app.modules.login_log.service import LoginLogService
from app.modules.user.service import User, user_service
from app.utils.datetime import strftime

from .models import AuthLoginSuccessModel, TokenModel, UserLoginRequestModel

# One shared message for "unknown user" and "wrong password".
INVALID_CREDENTIALS_MSG = "Invalid username or password"
# Verified against when the login name does not exist, to equalise timing.
DUMMY_PASSWORD_HASH = get_hashed_password("dummy-password-for-timing-only")


class AuthService:
    @staticmethod
    async def login(
        request: Request,
        login_model: UserLoginRequestModel,
        background_tasks: BackgroundTasks,
    ):
        login_name = login_model.login_name
        password = login_model.password
        captcha = login_model.captcha
        uuid = login_model.uuid
        verify_key = f"{settings.CAPTCHA_LOGIN_REDIS_PREFIX}:{uuid}"
        # Single use: consume the code now, whether it turns out right or wrong.
        captcha_code = await redis_client.getdel(verify_key)
        user = None
        try:
            if not captcha_code:
                raise BadRequestError(
                    msg="Captcha expired, please get a new one",
                    error_code=ErrorCode.AUTH_CAPTCHA_EXPIRED,
                )
            if captcha_code.lower() != captcha.lower():
                raise BadRequestError(
                    msg="Captcha error",
                    error_code=ErrorCode.AUTH_CAPTCHA_INVALID,
                )
            user = await user_service.get_one(User.login_name == login_name)
            if not user:
                # Same error and comparable timing as a wrong password, so the
                # response cannot be used to enumerate usernames.
                verify_password(password, DUMMY_PASSWORD_HASH)
                raise BadRequestError(
                    msg=INVALID_CREDENTIALS_MSG,
                    error_code=ErrorCode.AUTH_INVALID_CREDENTIALS,
                )
            if not user.is_active:
                raise BadRequestError(
                    msg="User not activated, please contact system administrator",
                    error_code=ErrorCode.AUTH_ACCOUNT_INACTIVE,
                )
            num_error_login = (
                int(user.num_error_login) if user.num_error_login is not None else 0
            )
            max_error_num = settings.MAX_ERROR_LOGIN_NUM
            lock_duration = settings.get_lock_duration()
            lock_duration_text = settings.get_lock_duration_text()

            if num_error_login > 0 and num_error_login % max_error_num == 0:
                # Exactly reached the lock count: is the lock still active?
                last_error_login_time = user.last_error_login
                if (
                    last_error_login_time is not None
                    and datetime.now() - last_error_login_time < lock_duration
                ):
                    next_valid_login_date = last_error_login_time + lock_duration
                    logger.warning(f"{login_name} locked until {next_valid_login_date}")
                    raise AccountLockError(
                        strftime(next_valid_login_date),
                        msg="Account has been locked, please try again later",
                    )
            if not verify_password(password, user.password):  # Password error
                user.num_error_login = num_error_login + 1
                user.last_error_login = datetime.now()
                db.session.add(user)
                await db.session.commit()
                if user.num_error_login % max_error_num == 0:
                    next_valid_login_date = user.last_error_login + lock_duration
                    raise AccountLockError(
                        strftime(next_valid_login_date),
                        msg=(
                            f"Continuous wrong input {max_error_num} times, "
                            f"the account will be locked {lock_duration_text}"
                        ),
                    )
                raise BadRequestError(
                    msg=INVALID_CREDENTIALS_MSG,
                    error_code=ErrorCode.AUTH_INVALID_CREDENTIALS,
                )
            if user.valid_state == 0:
                raise BadRequestError(
                    msg="Account not activated",
                    error_code=ErrorCode.AUTH_ACCOUNT_INACTIVE,
                )
            is_first_login = user.last_login_date is None
        except (BadRequestError, AccountLockError) as e:
            task = None
            if user:
                task = BackgroundTask(
                    LoginLogService.create,
                    **dict(
                        request=request,
                        user_id=user.id,
                        user_name=user.user_name,
                        status=0,
                        msg=e.msg,
                    ),
                )
            raise BadRequestError(
                msg=e.msg,
                data=e.data,
                error_code=e.error_code,
                background=task,
            )
        except Exception as e:
            raise e
        # login success
        user.num_error_login = 0
        user.last_ip = request.client.host
        user.last_login_date = datetime.now()
        db.session.add(user)
        await clear_user_cache([user.id])
        await db.session.commit()
        sid = await create_session(request=request, user=user)
        access_token, access_token_expire_time = await create_access_token(
            sub=str(user.id), sid=sid
        )
        refresh_token, refresh_token_expire_time = await create_refresh_token(
            sub=str(user.id), sid=sid
        )
        # success
        background_tasks.add_task(
            LoginLogService.create,
            **dict(
                request=request,
                user_id=user.id,
                user_name=user.user_name,
                status=1,
                msg="Login successful",
            ),
        )
        return AuthLoginSuccessModel(
            access_token=access_token,
            access_token_expire_time=access_token_expire_time,
            is_first_login=is_first_login,
            refresh_token=refresh_token,
            refresh_token_expire_time=refresh_token_expire_time,
        )

    @staticmethod
    async def logout(*, request: Request, refresh_token: str | None = None) -> None:
        token = get_token(request)
        user_id = request.user.id
        await redis_client.delete(f"{settings.TOKEN_REDIS_PREFIX}:{user_id}:{token}")
        if refresh_token:
            await redis_client.delete(
                f"{settings.TOKEN_REFRESH_REDIS_PREFIX}:{user_id}:{refresh_token}"
            )
        # Dropping the session is what makes every token of this device fail.
        sid = jwt_decode_claims(token).get("sid")
        if sid:
            await delete_session(user_id, sid)

    @staticmethod
    async def new_token(
        refresh_token: str, access_token: str | None = None
    ) -> TokenModel:
        try:
            claims = jwt_decode_claims(refresh_token)
        except TokenError:
            raise TokenError(msg="Refresh Token is invalid")
        user_id = int(claims["sub"])
        sid = claims.get("sid")
        if not sid or not await session_exists(user_id, sid):
            raise TokenError(msg="Refresh Token is invalid")
        current_user = await user_service.get_by_id(user_id)
        if not current_user:
            raise TokenError(msg="Refresh Token is invalid")
        if not current_user.is_active or not current_user.valid_state:
            raise AuthorizationError(
                msg="User has been locked, please contact system administrator"
            )
        (
            access_token_value,
            access_token_expire_time,
            refresh_token_value,
            refresh_token_expire_time,
        ) = await create_new_token(
            sub=str(current_user.id),
            sid=sid,
            old_refresh_token=refresh_token,
            old_access_token=access_token,
        )
        return TokenModel(
            access_token=access_token_value,
            access_token_expire_time=access_token_expire_time,
            refresh_token=refresh_token_value,
            refresh_token_expire_time=refresh_token_expire_time,
        )
