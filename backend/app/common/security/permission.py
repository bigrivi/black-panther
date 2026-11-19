from fastapi import Request

from .permissions import declared_custom_permission_values

# Sentinel permission meaning "any authenticated user"; rbac() passes it through.
ALLOW_AUTHENTICATED = "__authenticated__"


class RequestPermission:
    def __init__(self, value: str):
        if value not in declared_custom_permission_values():
            raise ValueError(
                f"Undefined permission {value!r}; declare it in "
                "app/common/security/permissions.py"
            )
        self.value = value

    async def __call__(self, request: Request):
        request.state.permission = self.value


class AllowAuthenticated:
    async def __call__(self, request: Request):
        request.state.permission = ALLOW_AUTHENTICATED
