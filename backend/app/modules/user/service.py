from datetime import datetime

from fastapi import Request
from sqlalchemy.orm import joinedload

from app.common.security.jwt import get_hashed_password
from app.common.service.base import ServiceBase
from app.config.settings import settings
from app.exception.errors import TokenError
from app.extensions import redis_client
from app.middleware.fastapi_sqlalchemy import db
from app.middleware.request_context import get_request
from app.modules.resource.action.models import Action
from app.modules.role.models import Role

from .models import CurrentUser, User, UserCreate


def _is_expired(value: datetime | None) -> bool:
    return value is not None and value < datetime.now()


def get_current_user() -> CurrentUser:
    request = get_request()
    return request.user


class UserService(ServiceBase[User]):
    def __init__(self):
        super().__init__(User)

    async def on_before_create(self, user_create: UserCreate, **kwargs):
        hashed_password = get_hashed_password(user_create.password)
        user_create.password = hashed_password

    async def on_after_update(
        self, entity: User, model: UserCreate, background_tasks=None
    ) -> None:
        # Role / permission changes must be visible on the next request.
        await UserService.clear_jwt_cache_user(user_id=entity.id)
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
        """Revoke every access / refresh token issued for a user."""
        for prefix in (
            settings.TOKEN_REDIS_PREFIX,
            settings.TOKEN_REFRESH_REDIS_PREFIX,
        ):
            await redis_client.delete_prefix(f"{prefix}:{user_id}:")
        await UserService.clear_jwt_cache_user(user_id=user_id)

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
    async def clear_jwt_cache_user(
        request: Request | None = None, user_id: int | None = None
    ):
        clear_user_id = user_id
        if request:
            clear_user_id = request.user.id
        if clear_user_id:
            await redis_client.delete(
                f"{settings.JWT_USER_REDIS_PREFIX}:{clear_user_id!s}"
            )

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
            ],
        )
        if (
            current_user is None
            or not current_user.is_active
            or not current_user.valid_state
            or _is_expired(current_user.expiry_at)
        ):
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
            update={"permissions": list(set(permissions))},
        )

    async def update_password(self, id, new_password: str):
        entity = await self.get_by_id(id)
        entity.password = get_hashed_password(new_password)
        entity.last_pwd_modify_date = datetime.now()
        db.session.add(entity)
        await db.session.flush()
        await db.session.commit()
        await self.revoke_all_tokens(id)


user_service = UserService()
