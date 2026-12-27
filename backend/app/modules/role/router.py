from app.registrar import register_router

from .api import router


@register_router("/role", ["role"])
def setup():
    return router
