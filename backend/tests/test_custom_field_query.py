"""CF-5: custom_data values can be filtered and sorted from the list API.

Every case goes through ``GET /api/toy`` with the same ``s``/``sort`` params
the frontend data provider sends. Definitions opt in via ``filterable`` /
``sortable``; the backend re-checks read-role visibility per user.
"""

import json

import pytest

from app.modules.custom_field.registry import custom_field_registry

pytestmark = pytest.mark.integration

PERMS = [
    "custom_field:create",
    "custom_field:list",
    "custom_field:edit",
    "toy:create",
    "toy:list",
    "toy:show",
    "toy:edit",
    "schema:list",
]


@pytest.fixture(autouse=True)
def _fresh_cache():
    custom_field_registry.invalidate("toy")
    yield
    custom_field_registry.invalidate("toy")


async def _editor(client, make_user, login) -> dict:
    await make_user("cfq-writer", "cfq-writer-pass-1", PERMS)
    response, headers = await login("cfq-writer", "cfq-writer-pass-1")
    assert response.status_code == 200, response.text
    return headers


async def _define(client, headers, key: str, **overrides) -> dict:
    payload = {"entity": "toy", "key": key, "type": "text", "label": {"en": key}}
    payload.update(overrides)
    response = await client.post("/api/custom_field", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]


async def _position_id(name: str = "cfq-position") -> int:
    from app.database.core import SessionLocal
    from app.modules.position.models import Position

    async with SessionLocal() as session:
        position = Position(name=name, code=name)
        session.add(position)
        await session.commit()
        return position.id


async def _create_toy(client, headers, position_id: int, custom_data=None) -> int:
    payload = {
        "text1": "toy",
        "text2": "toy",
        "position_id": position_id,
        "details": [],
    }
    if custom_data is not None:
        payload["custom_data"] = custom_data
    response = await client.post("/api/toy", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    return response.json()["data"]["id"]


async def _list(client, headers, search=None, sort=None):
    params: dict[str, str] = {}
    if search is not None:
        params["s"] = json.dumps(search)
    if sort is not None:
        params["sort"] = sort
    return await client.get("/api/toy", headers=headers, params=params)


def _ids(response) -> list[int]:
    return [row["id"] for row in response.json()["data"]]


async def _seed(client, headers, make_user, login):
    """Three toys with values plus a fourth without any custom data."""
    await _define(client, headers, "title_text", filterable=True, sortable=True)
    await _define(
        client, headers, "score", type="number", filterable=True, sortable=True
    )
    await _define(
        client,
        headers,
        "color_sel",
        type="select",
        filterable=True,
        options=[
            {"value": "red", "label": {"en": "Red"}},
            {"value": "blue", "label": {"en": "Blue"}},
        ],
    )
    await _define(
        client, headers, "flag", type="switch", filterable=True, sortable=True
    )
    await _define(
        client,
        headers,
        "tags",
        type="multiSelect",
        filterable=True,
        options=[
            {"value": "a", "label": {"en": "A"}},
            {"value": "b", "label": {"en": "B"}},
        ],
    )
    await _define(
        client, headers, "secret", filterable=True, sortable=True, read_roles=[999999]
    )
    await _define(client, headers, "sort_only", type="number", sortable=True)
    await _define(client, headers, "filter_only", filterable=True)
    await _define(client, headers, "plain")
    position_id = await _position_id()
    ids = [
        await _create_toy(
            client,
            headers,
            position_id,
            {
                "title_text": "Alpha",
                "score": 10,
                "color_sel": "red",
                "flag": True,
                "tags": ["a"],
                "sort_only": 3,
            },
        ),
        await _create_toy(
            client,
            headers,
            position_id,
            {
                "title_text": "beta",
                "score": 20,
                "color_sel": "blue",
                "flag": False,
                "tags": ["b"],
                "sort_only": 1,
            },
        ),
        await _create_toy(
            client,
            headers,
            position_id,
            {
                "title_text": "Alphabet",
                "score": 30,
                "color_sel": "red",
                "flag": True,
                "tags": ["a", "b"],
                "sort_only": 2,
            },
        ),
        await _create_toy(client, headers, position_id),
    ]
    return ids


async def test_filters_by_custom_values(client, make_user, login):
    headers = await _editor(client, make_user, login)
    alpha, beta, alphabet, empty = await _seed(client, headers, make_user, login)

    contains = await _list(
        client, headers, {"custom_data.title_text": {"$contL": "alp"}}
    )
    assert contains.status_code == 200, contains.text
    assert set(_ids(contains)) == {alpha, alphabet}

    exact = await _list(client, headers, {"custom_data.title_text": {"$eq": "Alpha"}})
    assert _ids(exact) == [alpha]

    greater = await _list(client, headers, {"custom_data.score": {"$gt": "15"}})
    assert set(_ids(greater)) == {beta, alphabet}

    between = await _list(client, headers, {"custom_data.score": {"$between": "15,35"}})
    assert set(_ids(between)) == {beta, alphabet}

    picked = await _list(client, headers, {"custom_data.color_sel": {"$eq": "red"}})
    assert set(_ids(picked)) == {alpha, alphabet}

    flag_eq = await _list(client, headers, {"custom_data.flag": {"$eq": True}})
    assert set(_ids(flag_eq)) == {alpha, alphabet}
    flag_text = await _list(client, headers, {"custom_data.flag": {"$eq": "true"}})
    assert set(_ids(flag_text)) == {alpha, alphabet}

    tagged = await _list(client, headers, {"custom_data.tags": {"$in": "b"}})
    assert set(_ids(tagged)) == {beta, alphabet}

    missing = await _list(client, headers, {"custom_data.title_text": {"$isnull": "1"}})
    assert _ids(missing) == [empty]


async def test_sorts_by_custom_values_nulls_last(client, make_user, login):
    headers = await _editor(client, make_user, login)
    alpha, beta, alphabet, empty = await _seed(client, headers, make_user, login)

    ours = {alpha, beta, alphabet, empty}
    asc = await _list(client, headers, sort="custom_data.score,ASC")
    assert asc.status_code == 200, asc.text
    assert [i for i in _ids(asc) if i in ours] == [alpha, beta, alphabet, empty]

    desc = await _list(client, headers, sort="custom_data.score,DESC")
    assert desc.status_code == 200, desc.text
    assert [i for i in _ids(desc) if i in ours] == [alphabet, beta, alpha, empty]


async def test_unmarked_or_invisible_fields_are_rejected(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _seed(client, headers, make_user, login)

    rejected = [
        ({"custom_data.plain": {"$eq": "x"}}, None),
        ({"custom_data.secret": {"$eq": "x"}}, None),
        ({"custom_data.sort_only": {"$eq": "1"}}, None),
        (None, "custom_data.filter_only,ASC"),
        (None, "custom_data.secret,ASC"),
        ({"custom_data.nope": {"$eq": "x"}}, None),
    ]
    for search, sort in rejected:
        response = await _list(client, headers, search, sort)
        assert response.status_code == 400, (search, sort, response.text)
        assert "invalid field" in response.json()["msg"]


async def test_schema_exposes_filter_sort_flags(client, make_user, login):
    headers = await _editor(client, make_user, login)
    await _define(client, headers, "flagged", filterable=True, sortable=True)

    response = await client.get("/api/schema/toy", headers=headers)
    assert response.status_code == 200, response.text
    fields = {field["name"]: field for field in response.json()["data"]["fields"]}
    assert fields["custom_data.flagged"]["filterable"] is True
    assert fields["custom_data.flagged"]["sortable"] is True
