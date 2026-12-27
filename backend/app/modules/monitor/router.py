from app.registrar import register_router

from .api import router


@register_router("/monitor", ["sys"])
def setup():
    return router
