from fastapi import Request

from .permissions import CUSTOM_PERMISSION_VALUES

# Sentinel permission meaning "any authenticated user"; rbac() passes it through.
ALLOW_AUTHENTICATED = "__authenticated__"


class RequestPermission:
    def __init__(self, value: str):
        if value not in CUSTOM_PERMISSION_VALUES:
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
