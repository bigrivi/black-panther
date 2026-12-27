from datetime import datetime

from sqlalchemy.orm import joinedload

from app.common.security.jwt import get_hashed_password
from app.common.security.session import delete_all_sessions
from app.common.security.user_cache import clear_user_cache
from app.common.service.base import ServiceBase
from app.config.settings import settings
from app.exception.codes import ErrorCode
from app.exception.errors import BadRequestError, TokenError
from app.extensions import redis_client
from app.middleware.fastapi_sqlalchemy import db
from app.middleware.request_context import get_request
from app.modules.attachment_file.models import AttachmentFile
from app.modules.resource.action.models import Action
from app.modules.role.models import Role

from .models import CurrentUser, User, UserCreate, UserProfile, UserProfileUpdate

# Fields a user may change about themselves; everything else is dropped.
PROFILE_EDITABLE_FIELDS = ("user_name", "email", "phone", "gender_id", "avatar_id")


def _is_expired(value: datetime | None) -> bool:
    return value is not None and value < datetime.now()


def is_inactive_user(user: User | CurrentUser) -> bool:
    """Whether an identity is disabled, soft-deleted or expired.

    Args:
        user: The ORM user or its cached ``CurrentUser`` projection.

    Returns:
        ``True`` when the identity must not be authenticated.
    """
    return not user.is_active or not user.valid_state or _is_expired(user.expiry_at)


def get_current_user() -> CurrentUser:
    request = get_request()
    return request.user


class UserService(ServiceBase[User]):
    def __init__(self):
        super().__init__(User)

    async def on_before_create(self, user_create: UserCreate, **kwargs):
        await super().on_before_create(user_create, **kwargs)
        hashed_password = get_hashed_password(user_create.password)
        user_create.password = hashed_password

    async def on_after_update(
        self, entity: User, model: UserCreate, background_tasks=None
    ) -> None:
        # Role / permission changes must be visible on the next request.
        await clear_user_cache([entity.id])
        if model is not None and (
            model.valid_state is False or model.is_active is False
        ):
            await self.revoke_all_tokens(entity.id)

    async def on_after_delete(
        self, entities: list[User], background_tasks=None
    ) -> None:
        for entity in entities or []:
            await self.revoke_all_tokens(entity.id)

    @staticmethod
    async def revoke_all_tokens(user_id: int) -> None:
        """Revoke every token of a user by dropping all of its sessions."""
        await delete_all_sessions(user_id)
        for prefix in (
            settings.TOKEN_REDIS_PREFIX,
            settings.TOKEN_REFRESH_REDIS_PREFIX,
        ):
            await redis_client.delete_prefix(f"{prefix}:{user_id}:")
        await clear_user_cache([user_id])

    async def get_by_role(
        self,
        role_id,
        load_role: bool | None = False,
        load_user_post: bool | None = False,
    ) -> list[User]:
        stmt = []
        options = []
        if load_role:
            options.append(joinedload(User.roles))
        if load_user_post:
            options.append(joinedload(User.user_posts))
        stmt.append(User.roles.any(Role.id == role_id))
        return await self.get_list(stmt, options=options)

    @staticmethod
    def get_current_user() -> CurrentUser:
        request = get_request()
        return request.user

    async def get_current_user_data(self, user_id) -> CurrentUser:
        current_user = await user_service.get(
            user_id,
            options=[
                joinedload(User.roles)
                .joinedload(Role.actions)
                .joinedload(Action.resource),
                joinedload(User.department),
            ],
        )
        if current_user is None or is_inactive_user(current_user):
            raise TokenError(msg="Token expired")
        permissions = []
        for role in current_user.roles:
            if not role.valid_state or _is_expired(role.expiry_at):
                continue
            for action in role.actions:
                if not action.valid_state or _is_expired(action.expiry_at):
                    continue
                permissions.append(f"{action.resource.key}:{action.name}")
        return CurrentUser.model_validate(
            current_user,
            from_attributes=True,
            update={
                "permissions": list(set(permissions)),
                # Cached with the identity: DEPARTMENT scope needs the subtree
                # prefix without an extra round trip per request.
                "department_path": (
                    current_user.department.path if current_user.department else None
                ),
            },
        )

    async def update_password(self, id, new_password: str):
        entity = await self.get_by_id(id)
        entity.password = get_hashed_password(new_password)
        entity.last_pwd_modify_date = datetime.now()
        db.session.add(entity)
        await db.session.flush()
        from app.modules.event_bus.events import publish

        await publish(
            "auth.password_changed",
            entity="user",
            entity_id=id,
            payload={"recipient_id": id},
            session=db.session,
        )
        await db.session.commit()
        await self.revoke_all_tokens(id)

    async def get_profile(self, user_id: int) -> UserProfile:
        """Read the caller's own profile.

        Args:
            user_id: The authenticated user's id.

        Returns:
            The profile fields the user owns.

        Raises:
            TokenError: When the account disappeared mid-session.
        """
        user = await self.get_by_id(user_id)
        if user is None:
            raise TokenError(msg="Token expired")
        return UserProfile.model_validate(user, from_attributes=True)

    async def update_profile(
        self, user_id: int, payload: UserProfileUpdate
    ) -> UserProfile:
        """Apply the whitelisted self-service profile fields.

        Args:
            user_id: The authenticated user's id.
            payload: Only the fields present in the body are written.

        Returns:
            The profile after the change.

        Raises:
            TokenError: When the account disappeared mid-session.
            BadRequestError: When ``avatar_id`` is not an image the caller uploaded.
        """
        user = await self.get_by_id(user_id)
        if user is None:
            raise TokenError(msg="Token expired")
        values = payload.model_dump(exclude_unset=True)
        if "avatar_id" in values:
            await self._claim_avatar(user_id, values["avatar_id"])
        for field in PROFILE_EDITABLE_FIELDS:
            if field in values:
                setattr(user, field, values[field])
        db.session.add(user)
        await db.session.commit()
        # ``phone`` / ``avatar_id`` are part of the cached identity.
        await clear_user_cache([user_id])
        return UserProfile.model_validate(user, from_attributes=True)

    async def get_avatar(self, user_id: int) -> AttachmentFile | None:
        """The attachment the caller set as their avatar, if any.

        Args:
            user_id: The authenticated user's id.

        Returns:
            The avatar attachment, or ``None`` when the user has no avatar.
        """
        user = await self.get_by_id(user_id)
        if user is None or user.avatar_id is None:
            return None
        return await db.session.get(AttachmentFile, user.avatar_id)

    @staticmethod
    async def _claim_avatar(user_id: int, avatar_id: int | None) -> None:
        """Check the avatar belongs to the caller, then mark it used.

        Raises:
            BadRequestError: When the attachment is missing, uploaded by somebody
                else, or not an image.
        """
        if avatar_id is None:
            return
        attachment = await db.session.get(AttachmentFile, avatar_id)
        if (
            attachment is None
            or attachment.author_id != user_id
            or not (attachment.mime_type or "").startswith("image/")
        ):
            raise BadRequestError(
                msg="Avatar must be an image you uploaded",
                error_code=ErrorCode.USER_AVATAR_INVALID,
            )
        attachment.is_used = True
        db.session.add(attachment)


user_service = UserService()
