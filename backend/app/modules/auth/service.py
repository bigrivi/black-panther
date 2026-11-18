from datetime import datetime, timedelta

from fastapi import BackgroundTasks, Request
from starlette.background import BackgroundTask

from app.common.security.jwt import (
    create_access_token,
    create_new_token,
    create_refresh_token,
    get_token,
    jwt_decode,
    verify_password,
)
from app.config.settings import settings
from app.exception.errors import (
    AccountLockError,
    AuthorizationError,
    BadRequestError,
    NotFoundError,
    TokenError,
)
from app.extensions import logger, redis_client
from app.middleware.fastapi_sqlalchemy import db
from app.modules.login_log.service import LoginLogService
from app.modules.user.service import User, UserService, user_service
from app.utils.datetime import strftime

from .models import AuthLoginSuccessModel, TokenModel, UserLoginRequestModel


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
                raise BadRequestError(msg="Captcha expired, please get a new one")
            if captcha_code.lower() != captcha.lower():
                raise BadRequestError(msg="Captcha error")
            user = await user_service.get_one(User.login_name == login_name)
            if not user:
                raise NotFoundError(msg="Invalid username or password")
            if not user.is_active:
                raise BadRequestError(
                    msg="User not activated, please contact system administrator"
                )
            num_error_login = (
                int(user.num_error_login) if user.num_error_login is not None else 0
            )
            lock_time_value = settings.LOGIN_LOCK_TIME_VALUE
            lock_time_unit = settings.LOGIN_LOCK_TIME_UNIT
            tmp_lock_str = str(lock_time_value)
            if lock_time_unit == "min":
                tmp_lock_str = tmp_lock_str + " minutes"
            elif lock_time_unit == "hour":
                tmp_lock_str = tmp_lock_str + " hours"

            if (
                num_error_login > 0
                and num_error_login % settings.MAX_ERROR_LOGIN_NUM == 0
            ):  # Exactly reached lock count
                last_error_login_time = datetime.strptime(
                    str(user.last_error_login), "%Y-%m-%d %H:%M:%S"
                )
                if lock_time_unit == "min":
                    past_value = (datetime.now() - last_error_login_time).seconds / 60
                elif lock_time_unit == "hour":
                    past_value = (datetime.now() - last_error_login_time).seconds / 3600
                if past_value <= lock_time_value:
                    rest_time_value = lock_time_value - past_value
                    logger.warning(f"{login_name} lock rest {rest_time_value} ")
                    next_valid_login_date = user.last_error_login + timedelta(
                        minutes=settings.LOGIN_LOCK_TIME_VALUE
                    )
                    raise AccountLockError(
                        strftime(next_valid_login_date),
                        msg="Account has been locked, please try again later",
                    )
            if not verify_password(password, user.password):  # Password error
                user.num_error_login = num_error_login + 1
                if user.num_error_login % settings.MAX_ERROR_LOGIN_NUM == 0:
                    user.last_error_login = datetime.now()
                    db.session.add(user)
                    await db.session.commit()
                    next_valid_login_date = user.last_error_login + timedelta(
                        minutes=settings.LOGIN_LOCK_TIME_VALUE
                    )
                    raise AccountLockError(
                        strftime(next_valid_login_date),
                        msg=f"Continuous wrong input {settings.MAX_ERROR_LOGIN_NUM} times, the account will be locked {tmp_lock_str}",
                    )
                else:
                    db.session.add(user)
                    await db.session.commit()
                    if user.num_error_login >= 2:
                        raise BadRequestError(
                            msg=f"Already {user.num_error_login} consecutive wrong inputs, will be locked for 30 minutes if 5 consecutive errors"
                        )
                    else:
                        raise BadRequestError(msg="User password error")
            if user.valid_state == 0:
                raise BadRequestError(msg="Account not activated")
            is_first_login = user.last_login_date is None
        except NotFoundError as e:
            raise NotFoundError(msg=e.msg)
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
            raise BadRequestError(msg=e.msg, data=e.data, background=task)
        except Exception as e:
            raise e
        # login success
        user.num_error_login = 0
        user.last_ip = request.client.host
        user.last_login_date = datetime.now()
        db.session.add(user)
        await UserService.clear_jwt_cache_user(user_id=user.id)
        await db.session.commit()
        access_token, access_token_expire_time = await create_access_token(
            sub=str(user.id)
        )
        refresh_token, refresh_token_expire_time = await create_refresh_token(
            sub=str(user.id)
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

    @staticmethod
    async def new_token(
        refresh_token: str, access_token: str | None = None
    ) -> TokenModel:
        try:
            user_id = jwt_decode(refresh_token)
        except TokenError:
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
            old_refresh_token=refresh_token,
            old_access_token=access_token,
        )
        return TokenModel(
            access_token=access_token_value,
            access_token_expire_time=access_token_expire_time,
            refresh_token=refresh_token_value,
            refresh_token_expire_time=refresh_token_expire_time,
        )
