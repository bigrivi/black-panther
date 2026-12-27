"""P3-6: PyJWT replaced python-jose without changing the error contract."""

import time

import jwt
import pytest

from app.common.security.jwt import jwt_decode
from app.config.settings import settings
from app.exception.errors import TokenError

pytestmark = pytest.mark.unit


def encode(payload: dict) -> str:
    return jwt.encode(
        payload, settings.TOKEN_SECRET_KEY, algorithm=settings.TOKEN_ALGORITHM
    )


def test_round_trip_returns_the_user_id() -> None:
    token = encode({"sub": "7", "exp": int(time.time()) + 60})

    assert jwt_decode(token) == 7


def test_expired_token_still_reports_expiry() -> None:
    token = encode({"sub": "7", "exp": int(time.time()) - 60})

    with pytest.raises(TokenError, match="Token expired"):
        jwt_decode(token)


def test_garbage_token_is_invalid() -> None:
    with pytest.raises(TokenError, match="Invalid token"):
        jwt_decode("not-a-token")


def test_missing_subject_is_invalid() -> None:
    token = encode({"exp": int(time.time()) + 60})

    with pytest.raises(TokenError, match="Invalid token"):
        jwt_decode(token)
