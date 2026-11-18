from fastapi import APIRouter

from app.registrar import register_router

from .api import router as schema_router


@register_router("/schema", ["schema"])
def setup():
    router = APIRouter()
    router.include_router(schema_router)
    return router
