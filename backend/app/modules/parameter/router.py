from app.registrar import register_router

from .api import router


@register_router("/parameter", ["parameter"])
def setup():
    return router
