from fastapi import Request

# Sentinel permission meaning "any authenticated user"; rbac() passes it through.
ALLOW_AUTHENTICATED = "__authenticated__"


class RequestPermission:
    def __init__(self, value: str):
        self.value = value

    async def __call__(self, request: Request):
        request.state.permission = self.value


class AllowAuthenticated:
    async def __call__(self, request: Request):
        request.state.permission = ALLOW_AUTHENTICATED
