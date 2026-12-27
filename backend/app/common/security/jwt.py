import json
import time
from uuid import uuid4

import bcrypt
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPBearer
from fastapi.security.utils import get_authorization_scheme_param
from jwt import ExpiredSignatureError, InvalidTokenError

from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import AuthorizationError, TokenError
from app.extensions.redis import redis_client
from app.modules.user.models import CurrentUser

from .user_cache import user_cache_key


def get_credentials(credentials: str | None = Depends(HTTPBearer(auto_error=False))):
    if not credentials:
        raise AuthorizationError(
            msg="Not authenticated",
            error_code=ErrorCode.AUTH_NOT_AUTHENTICATED,
        )


DependsJwtAuth = Depends(get_credentials)


def get_token(request: Request) -> str:
    """
    Get token from request header

    :return:
    """
    authorization = request.headers.get("Authorization")
    scheme, token = get_authorization_scheme_param(authorization)
    if not authorization or scheme.lower() != "bearer":
        raise TokenError(msg="Invalid token")
    return token


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def get_hashed_password(password: str) -> str:
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")


async def create_access_token(sub: str, sid: str):
    expiry_at = int(time.time()) + settings.TOKEN_EXPIRE_SECONDS
    # iat/jti keep tokens unique even for identical claims within one second.
    to_encode = {
        "exp": expiry_at,
        "sub": sub,
        "sid": sid,
        "iat": int(time.time()),
        "jti": uuid4().hex,
    }
    encoded_jwt = jwt.encode(
        to_encode, settings.TOKEN_SECRET_KEY, algorithm=settings.TOKEN_ALGORITHM
    )
    key = f"{settings.TOKEN_REDIS_PREFIX}:{sub}:{encoded_jwt}"
    await redis_client.setex(key, settings.TOKEN_EXPIRE_SECONDS, encoded_jwt)
    return encoded_jwt, expiry_at


async def create_refresh_token(sub: str, sid: str):
    expiry_at = int(time.time()) + settings.TOKEN_REFRESH_EXPIRE_SECONDS
    to_encode = {
        "exp": expiry_at,
        "sub": sub,
        "sid": sid,
        "iat": int(time.time()),
        "jti": uuid4().hex,
    }
    encoded_jwt = jwt.encode(
        to_encode, settings.TOKEN_SECRET_KEY, algorithm=settings.TOKEN_ALGORITHM
    )
    key = f"{settings.TOKEN_REFRESH_REDIS_PREFIX}:{sub}:{encoded_jwt}"
    await redis_client.setex(key, settings.TOKEN_REFRESH_EXPIRE_SECONDS, encoded_jwt)
    return encoded_jwt, expiry_at


async def create_new_token(
    sub: str, sid: str, old_refresh_token: str, old_access_token: str | None = None
):
    """
    Rotate a token pair: revoke the old refresh (and access, if given) first,
    then issue and store a new pair under the same session.

    :param sub: user id as string
    :param sid: session id, kept unchanged so the device stays one session
    :param old_refresh_token: the refresh token to verify and revoke
    :param old_access_token: optional access token to revoke as well
    :return: (access_token, access_expiry, refresh_token, refresh_expiry)
    """
    try:
        jwt_decode(old_refresh_token)
    except TokenError:
        raise TokenError(msg="Refresh Token is invalid")

    refresh_key = f"{settings.TOKEN_REFRESH_REDIS_PREFIX}:{sub}:{old_refresh_token}"
    redis_refresh_token = await redis_client.get(refresh_key)
    if not redis_refresh_token or redis_refresh_token != old_refresh_token:
        raise TokenError(msg="Refresh Token has expired")

    # Revoke first so a concurrent retry cannot mint two pairs from one refresh.
    await redis_client.delete(refresh_key)
    if old_access_token:
        await redis_client.delete(
            f"{settings.TOKEN_REDIS_PREFIX}:{sub}:{old_access_token}"
        )

    access_token, access_token_expire_time = await create_access_token(sub, sid)
    refresh_token, refresh_token_expire_time = await create_refresh_token(sub, sid)
    return (
        access_token,
        access_token_expire_time,
        refresh_token,
        refresh_token_expire_time,
    )


def jwt_decode_claims(token: str) -> dict:
    """Decode and validate a token, returning its whole payload.

    Args:
        token: The encoded JWT.

    Returns:
        The verified claims.

    Raises:
        TokenError: The token is expired, malformed, or has no valid subject.
    """
    try:
        payload = jwt.decode(
            token, settings.TOKEN_SECRET_KEY, algorithms=[settings.TOKEN_ALGORITHM]
        )
        user_id = int(payload["sub"])
        if not user_id:
            raise TokenError(msg="Invalid token")
    except ExpiredSignatureError:
        raise TokenError(msg="Token expired", error_code=ErrorCode.AUTH_TOKEN_EXPIRED)
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise TokenError(msg="Invalid token")
    return payload


def jwt_decode(token: str) -> int:
    """
    Decode token

    :param token:
    :return: the user id
    """
    return int(jwt_decode_claims(token)["sub"])


async def jwt_authentication(token: str) -> CurrentUser:
    """
    JWT authentication

    :param token:
    :return:
    """
    from app.common.security.session import session_exists, touch_session

    claims = jwt_decode_claims(token)
    user_id = int(claims["sub"])
    sid = claims.get("sid")
    key = f"{settings.TOKEN_REDIS_PREFIX}:{user_id}:{token}"
    token_verify = await redis_client.get(key)
    if not token_verify:
        raise TokenError(msg="Token expired", error_code=ErrorCode.AUTH_TOKEN_EXPIRED)
    # A deleted session invalidates its tokens immediately, even when the token
    # key itself has not expired yet.
    if not sid or not await session_exists(user_id, sid):
        raise TokenError(msg="Token expired", error_code=ErrorCode.AUTH_TOKEN_EXPIRED)
    await touch_session(user_id, sid)
    return await load_current_user(user_id)


async def load_current_user(user_id: int) -> CurrentUser:
    """Load an active user, reusing the short-lived Redis identity cache.

    Shared by JWT and personal-access-token authentication (P4-12) so both
    paths enforce the same disabled/deleted checks.

    Args:
        user_id: The authenticated user's id.

    Returns:
        The user with its current permissions.

    Raises:
        TokenError: The user was deleted or disabled.
    """
    # Imported here: user.service imports this module for the password helpers.
    from app.modules.user.service import is_inactive_user, user_service

    cache_key = user_cache_key(user_id)
    cached = await redis_client.get(cache_key)
    if cached:
        user = CurrentUser.model_validate(json.loads(cached))
        # The cached copy still has to pass the state check: a user disabled
        # while its key was still valid must lose access immediately.
        if is_inactive_user(user):
            await redis_client.delete(cache_key)
            raise TokenError(
                msg="Token expired", error_code=ErrorCode.AUTH_TOKEN_EXPIRED
            )
        return user
    user = await user_service.get_current_user_data(user_id)
    await redis_client.setex(
        cache_key,
        settings.JWT_USER_REDIS_EXPIRE_SECONDS,
        user.model_dump_json(),
    )
    return user
