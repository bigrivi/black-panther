"""P0-7: operation logs mask sensitive values and survive malformed bodies."""

import asyncio

import pytest

from app.middleware.operation_log import (
    MASK_VALUE,
    MAX_LOGGED_STRING_LENGTH,
    mask_operation_args,
)

pytestmark = pytest.mark.integration


class TestMaskOperationArgsUnit:
    def test_masks_top_level_and_nested_keys_case_insensitive(self):
        payload = {
            "Password": "leak",
            "nested": {"SECRET": "leak", "ok": "visible"},
            "items": [{"token": "leak", "name": "keep"}],
        }
        masked = mask_operation_args(payload)
        assert masked["Password"] == MASK_VALUE
        assert masked["nested"]["SECRET"] == MASK_VALUE
        assert masked["nested"]["ok"] == "visible"
        assert masked["items"][0]["token"] == MASK_VALUE
        assert masked["items"][0]["name"] == "keep"
        # input untouched
        assert payload["Password"] == "leak"

    def test_truncates_oversized_strings(self):
        long = "x" * (MAX_LOGGED_STRING_LENGTH + 1)
        masked = mask_operation_args({"blob": long})
        assert masked["blob"].endswith("...<truncated>")
        assert len(masked["blob"]) == MAX_LOGGED_STRING_LENGTH + len("...<truncated>")

    def test_depth_cap(self):
        nested = {"value": "bottom"}
        for _ in range(12):
            nested = {"child": nested}
        masked = mask_operation_args(nested)
        # Beyond MAX_MASK_DEPTH everything collapses to the mask value.
        assert "bottom" not in str(masked)


async def _poll_operation_log(path: str, attempts: int = 40):
    from sqlmodel import select

    from app.database.core import SessionLocal
    from app.modules.operation_log.models import OperationLog

    for _ in range(attempts):
        async with SessionLocal() as session:
            log = (
                await session.exec(
                    select(OperationLog).where(OperationLog.path == path)
                )
            ).first()
            if log is not None:
                return log
        await asyncio.sleep(0.05)
    raise AssertionError(f"No operation log recorded for {path}")


async def test_user_create_log_masks_password(client, make_user, login):
    await make_user("admin", "admin-pass-123", ["user:create"])
    _, headers = await login("admin", "admin-pass-123")
    response = await client.post(
        "/api/user",
        headers=headers,
        json={
            "login_name": "newbie",
            "user_name": "newbie",
            "password": "super-secret-999",
            "profile": {"secret": "nested-secret"},
        },
    )
    assert response.status_code in (200, 201)

    log = await _poll_operation_log("/api/user")
    assert log.args["password"] == MASK_VALUE
    assert log.args["profile"]["secret"] == MASK_VALUE
    assert log.args["login_name"] == "newbie"
    assert "super-secret-999" not in str(log.args)


async def test_invalid_json_body_does_not_break_logging(client, make_user, login):
    await make_user("admin", "admin-pass-123", ["user:create"])
    _, headers = await login("admin", "admin-pass-123")
    response = await client.post(
        "/api/user",
        headers=headers | {"Content-Type": "application/json"},
        content=b"{not valid json",
    )
    assert response.status_code in (200, 400, 422)

    log = await _poll_operation_log("/api/user")
    assert log.args is not None
