from app.registrar import register_router

from .api import router


@register_router("/search", ["sys"])
def setup():
    return router
