from app.registrar import register_router

from .api import router


@register_router("/toy", ["sys"])
def setup():
    return router
