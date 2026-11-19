"""Token verification shared by the auth middleware and the tests (P4-12)."""

from app.common.security.jwt import load_current_user
from app.exception.errors import TokenError
from app.modules.user.models import CurrentUser

from .models import ApiToken
from .service import api_token_service, hash_token, is_expired, touch_last_used


async def pat_authentication(token: str) -> tuple[CurrentUser, ApiToken]:
    """Resolve a ``bp_pat_`` token to its owner.

    Permissions are the user's current permissions, not a snapshot taken when
    the token was created: revoking a role revokes it for every token too.

    Args:
        token: The plaintext Bearer token.

    Returns:
        The authenticated user and the token row that matched.

    Raises:
        TokenError: The token is unknown, revoked or expired, or the owner is
            disabled or deleted.
    """
    row = await api_token_service.find_by_hash(hash_token(token))
    if row is None or is_expired(row):
        raise TokenError(msg="Token expired")
    user = await load_current_user(row.user_id)
    await touch_last_used(row.id)
    return user, row
