"""Personal access token storage and verification (P4-12)."""

import hashlib
import secrets
from datetime import datetime, timezone

from sqlalchemy.future import select

from app.common.service.base import ServiceBase
from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors
from app.middleware.fastapi_sqlalchemy import db

from .models import ApiToken, ApiTokenCreate, ApiTokenPublic


def hash_token(token: str) -> str:
    """The stored form of a token: SHA-256 hex digest."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_token() -> tuple[str, str]:
    """Create a token, returning ``(plaintext, hash)``.

    The plaintext is shown once to the owner; only the hash is persisted.
    """
    token = f"{settings.PAT_TOKEN_PREFIX}{secrets.token_urlsafe(32)}"
    return token, hash_token(token)


def token_prefix(token: str) -> str:
    """A short, non-secret slice used to identify a token in a list."""
    return token[: len(settings.PAT_TOKEN_PREFIX) + 8]


def is_expired(token: ApiToken) -> bool:
    """Whether the token may no longer authenticate."""
    now = datetime.now()
    if not token.valid_state:
        return True
    if token.expiry_at is not None and _naive(token.expiry_at) <= now:
        return True
    if token.expires_at is not None and _naive(token.expires_at) <= now:
        return True
    return False


def _naive(value: datetime) -> datetime:
    """Drop the timezone; the column is a plain ``DateTime`` on both backends."""
    return (
        value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
    )


class ApiTokenService(ServiceBase[ApiToken]):
    def __init__(self):
        super().__init__(ApiToken)

    async def create_token(
        self, user_id: int, payload: ApiTokenCreate
    ) -> tuple[ApiToken, str]:
        """Create a token for ``user_id`` and return ``(row, plaintext)``."""
        plaintext, token_hash = generate_token()
        token = ApiToken(
            user_id=user_id,
            name=payload.name,
            prefix=token_prefix(plaintext),
            token_hash=token_hash,
            expires_at=_naive(payload.expires_at) if payload.expires_at else None,
        )
        db.session.add(token)
        await db.session.commit()
        await db.session.refresh(token)
        return token, plaintext

    async def list_user_tokens(self, user_id: int) -> list[ApiToken]:
        """The caller's live tokens, newest first."""
        return await self.get_list(
            [ApiToken.user_id == user_id],
            sorts=[{"field": "id", "sort": "DESC"}],
        )

    async def list_all_tokens(self) -> list[ApiToken]:
        """Every token, including revoked ones, for administrators."""
        return await self.get_list(
            [],
            include_deleted=True,
            sorts=[{"field": "id", "sort": "DESC"}],
        )

    async def revoke_user_token(self, user_id: int, token_id: int) -> None:
        """Revoke one of the caller's own tokens.

        Raises:
            NotFoundError: When the token does not exist or belongs to another
                user; the two cases are indistinguishable on purpose.
        """
        token = await self.get(token_id)
        if token is None or token.user_id != user_id:
            raise errors.NotFoundError(msg="Token not found")
        await self._revoke(token)

    async def revoke_by_id(self, token_id: int) -> None:
        """Revoke any token, for administrators.

        Raises:
            NotFoundError: When the token does not exist.
        """
        token = await self.get(token_id)
        if token is None:
            raise errors.NotFoundError(msg="Token not found")
        await self._revoke(token)

    @staticmethod
    async def _revoke(token: ApiToken) -> None:
        token.valid_state = False
        token.expiry_at = datetime.now()
        db.session.add(token)
        await db.session.commit()

    @staticmethod
    async def find_by_hash(token_hash: str) -> ApiToken | None:
        """Look a token up by its hash, ignoring soft-deleted rows."""
        return await db.session.scalar(
            select(ApiToken).where(
                ApiToken.token_hash == token_hash,
                ApiToken.valid_state == True,  # noqa: E712 - SQLAlchemy filter
            )
        )


def to_public(token: ApiToken) -> ApiTokenPublic:
    """Strip ``token_hash`` before the row leaves the server."""
    return ApiTokenPublic.model_validate(token, from_attributes=True)


async def touch_last_used(token_id: int) -> None:
    """Record usage at most once per ``PAT_TOUCH_SECONDS``.

    A separate session: the request's session may never commit a read-only
    request, and this bookkeeping must not be rolled back with it.
    """
    async with SessionLocal() as session:
        token = await session.get(ApiToken, token_id)
        if token is None:
            return
        now = datetime.now()
        if (
            token.last_used_at is not None
            and (now - token.last_used_at).total_seconds() < settings.PAT_TOUCH_SECONDS
        ):
            return
        token.last_used_at = now
        session.add(token)
        await session.commit()


api_token_service = ApiTokenService()
