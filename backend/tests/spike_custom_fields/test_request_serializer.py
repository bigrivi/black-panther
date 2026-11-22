"""CF-0 spike: ``field_serializer`` can read the request context.

This is the contract CF-4 relies on to strip invisible custom keys while the
response is serialized. It needs no database, so it always runs.
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, field_serializer

from app.common.response.response_schema import ResponseModel
from app.middleware.request_context import RequestContextMiddleware, get_request


class SpikePublic(BaseModel):
    id: int
    custom_data: dict | None = None

    @field_serializer("custom_data")
    def strip_invisible(self, value: dict | None, _info):
        request = get_request()
        if request is None:
            return {}
        return {"path": request.url.path, "keys": sorted(value or {})}


app = FastAPI()
app.add_middleware(RequestContextMiddleware)


@app.get("/one", response_model=ResponseModel[SpikePublic])
async def one():
    return ResponseModel.create(SpikePublic(id=1, custom_data={"a": 1, "b": 2}))


@app.get("/many", response_model=ResponseModel[list[SpikePublic]])
async def many():
    return ResponseModel.create(
        [SpikePublic(id=1, custom_data={"a": 1}), SpikePublic(id=2)]
    )


def test_serializer_sees_the_request():
    client = TestClient(app)

    one = client.get("/one").json()["data"]["custom_data"]
    many = client.get("/many").json()["data"]

    assert one == {"path": "/one", "keys": ["a", "b"]}
    assert [row["custom_data"] for row in many] == [
        {"path": "/many", "keys": ["a"]},
        {"path": "/many", "keys": []},
    ]


def test_serializer_denies_without_a_request():
    assert (
        SpikePublic(id=3, custom_data={"x": 1}).model_dump(mode="json")["custom_data"]
        == {}
    )
