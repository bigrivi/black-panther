"""Path ids arrive as text; every dialect must coerce them to the key type.

BetterCRUD declares the path parameter as ``Union[int, str]`` and splits
comma separated ids into a list of strings, then hands them to
``Session.get``. MySQL coerces ``'1'`` to a bigint, PostgreSQL does not, so
the detail, update and delete routes all failed there with a driver error.
"""

import pytest

pytestmark = pytest.mark.integration


async def _new_parameter(key: str) -> int:
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    async with SessionLocal() as session:
        parameter = Parameter(name=key, key=key, value="v1")
        session.add(parameter)
        await session.commit()
        await session.refresh(parameter)
        return parameter.id


async def _parameter_exists(parameter_id: int) -> bool:
    from app.database.core import SessionLocal
    from app.modules.parameter.models import Parameter

    async with SessionLocal() as session:
        parameter = await session.get(Parameter, parameter_id)
        return parameter is not None and parameter.expiry_at is None


async def test_detail_route_accepts_a_text_id(client, make_user, login):
    parameter_id = await _new_parameter("id-coercion-get")
    await make_user("id-reader", "password-123", ["parameter:list", "parameter:show"])
    response, headers = await login("id-reader", "password-123")
    assert response.status_code == 200, response.text

    detail = await client.get(f"/api/parameter/{parameter_id}", headers=headers)

    assert detail.status_code == 200, detail.text
    assert detail.json()["data"]["id"] == parameter_id


async def test_delete_route_accepts_a_text_id(client, make_user, login):
    parameter_id = await _new_parameter("id-coercion-delete")
    await make_user(
        "id-deleter", "password-123", ["parameter:list", "parameter:delete"]
    )
    response, headers = await login("id-deleter", "password-123")
    assert response.status_code == 200, response.text

    deleted = await client.delete(f"/api/parameter/{parameter_id}", headers=headers)

    assert deleted.status_code == 200, deleted.text
    assert not await _parameter_exists(parameter_id)
