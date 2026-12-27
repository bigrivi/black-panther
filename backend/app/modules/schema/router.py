from fastapi import APIRouter, Depends

from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.registrar import register_router

from .api import get_module_index, router as schema_router


@register_router("/schema", ["schema"])
def setup():
    router = APIRouter()
    # The module index lives at /api/schema itself, while the per-module routes
    # below keep the /{module} path. Both are added to the same router: FastAPI
    # rejects an empty path only when including a router with an empty prefix.
    router.add_api_route(
        "",
        get_module_index,
        methods=["GET"],
        dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    )
    router.include_router(schema_router)
    return router
