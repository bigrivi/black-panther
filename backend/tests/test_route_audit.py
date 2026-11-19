"""P0-8: every /api route must be public or guarded by JWT + RBAC."""

import pytest
from fastapi.routing import iter_route_contexts

from app.common.security.jwt import get_credentials
from app.common.security.rbac import rbac
from app.config.settings import settings


def _collect_calls(dependant, seen: set[int]) -> set:
    """Recursively gather the callables of a route's dependency tree."""
    calls = set()
    stack = [dependant]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if current.call is not None:
            calls.add(current.call)
        stack.extend(current.dependencies)
    return calls


def _api_routes():
    from main import app

    return [
        route
        for route in iter_route_contexts(app.routes)
        if (route.path or "").startswith(settings.FASTAPI_API_PATH)
    ]


def test_every_api_route_is_public_or_guarded():
    missing = []
    for route in _api_routes():
        if route.path in settings.AUTH_PUBLIC_PATHS:
            continue
        calls = _collect_calls(route.dependant, set())
        has_jwt = get_credentials in calls
        has_rbac = rbac in calls
        if not (has_jwt and has_rbac):
            missing.append(
                f"{sorted(route.methods)} {route.path} (jwt={has_jwt}, rbac={has_rbac})"
            )
    assert not missing, "Unguarded API routes:\n" + "\n".join(sorted(missing))


def test_audit_covers_the_known_sensitive_routes():
    """Guard against a silently empty audit (e.g. routes not yet registered)."""
    paths = {route.path for route in _api_routes()}
    assert "/api/user/me" in paths
    assert "/api/attachment_file/{id}/download" in paths
    assert "/api/schema/{module}" in paths


def test_public_paths_are_real_routes():
    paths = {route.path for route in _api_routes()}
    for public_path in settings.AUTH_PUBLIC_PATHS:
        assert public_path in paths, f"AUTH_PUBLIC_PATHS entry {public_path} is stale"


@pytest.mark.parametrize("public_path", settings.AUTH_PUBLIC_PATHS)
def test_public_paths_declare_no_rbac(public_path):
    """A public route must not require RBAC, or it could never be reached."""
    for route in _api_routes():
        if route.path != public_path:
            continue
        calls = _collect_calls(route.dependant, set())
        assert rbac not in calls
