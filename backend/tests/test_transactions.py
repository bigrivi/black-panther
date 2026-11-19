"""P3-5: replacing a role's permissions validates every action before writing.

The request-level transaction model is documented in
``docs/refactor/transactions.md``; this test pins the one multi-step flow the
task named, so a future rewrite cannot turn a validation error into a partial
update.
"""

import pytest
from sqlalchemy import select

from app.common.model.link import RoleActionLink
from app.database.core import SessionLocal
from app.exception.errors import NotFoundError
from app.middleware.fastapi_sqlalchemy import db
from app.modules.resource.action.models import Action
from app.modules.resource.models import Resource
from app.modules.role.models import Role
from app.modules.role.service import role_service

MISSING_ACTION_ID = 99_999_999


async def test_update_role_actions_keeps_actions_when_one_id_is_unknown(client):
    async with SessionLocal() as session:
        resource = Resource(name="atomic", key="atomic", valid_state=True)
        session.add(resource)
        await session.flush()
        action = Action(name="list", resource_id=resource.id, valid_state=True)
        role = Role(name="atomic", code="atomic", valid_state=True)
        session.add_all([action, role])
        await session.flush()
        session.add(RoleActionLink(role_id=role.id, action_id=action.id))
        await session.commit()
        role_id, action_id = role.id, action.id

    async with db():
        with pytest.raises(NotFoundError):
            await role_service.update_role_actions(
                None, role_id, [action_id, MISSING_ACTION_ID]
            )

    async with SessionLocal() as session:
        links = await session.scalars(
            select(RoleActionLink).where(RoleActionLink.role_id == role_id)
        )
        assert [link.action_id for link in links] == [action_id]
