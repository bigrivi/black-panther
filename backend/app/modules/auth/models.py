from datetime import datetime

from pydantic import BaseModel, Field


class TokenModel(BaseModel):
    access_token: str
    access_token_expire_time: int
    refresh_token: str
    refresh_token_expire_time: int


class AuthLoginSuccessModel(TokenModel):
    is_first_login: bool


class UserLoginRequestModel(BaseModel):
    login_name: str = Field(..., min_length=2)
    password: str = Field(..., min_length=2)
    captcha: str = Field(...)
    uuid: str = Field(..., description="UUID")


class SessionPublic(BaseModel):
    """One login session, as listed for its owner or for an administrator."""

    sid: str
    user_id: int
    user_name: str | None = None
    login_name: str | None = None
    ip: str
    user_agent: str
    os: str | None = None
    browser: str | None = None
    device: str | None = None
    login_time: datetime
    last_seen: datetime
    current: bool = False


class SessionPage(BaseModel):
    """A page of sessions, shaped like the CRUD list payload."""

    items: list[SessionPublic]
    total: int
