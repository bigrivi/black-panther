"""Personal access tokens (P4-12).

Only the SHA-256 hash of a token is stored; the plaintext is returned once, on
creation, and can never be read back. ``prefix`` is a short, non-secret slice
of the token so the owner can tell two tokens apart.
"""

from datetime import datetime

from sqlmodel import BIGINT, Field, SQLModel

from app.common.model import BaseMixin


class ApiTokenBase(SQLModel):
    user_id: int = Field(sa_type=BIGINT, foreign_key="user.id", index=True)
    name: str
    prefix: str = Field(index=True)
    token_hash: str = Field(index=True, unique=True)
    expires_at: datetime | None = Field(default=None, index=True)
    last_used_at: datetime | None = None


class ApiToken(ApiTokenBase, BaseMixin, table=True):
    __tablename__ = "api_token"
    # The hash is a credential; ``last_used_at`` is bookkeeping on every request.
    __audit_exclude_fields__ = ("token_hash", "last_used_at")


class ApiTokenPublic(SQLModel):
    id: int
    user_id: int
    name: str
    prefix: str
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    valid_state: bool | None = None
    created_at: datetime | None = None


class ApiTokenCreated(ApiTokenPublic):
    """The one and only response carrying the plaintext token."""

    token: str


class ApiTokenCreate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    expires_at: datetime | None = None


class ApiTokenPage(SQLModel):
    items: list[ApiTokenPublic]
    total: int
