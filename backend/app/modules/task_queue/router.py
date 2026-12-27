from app.registrar import register_router

from .api import router


@register_router("/task", ["sys"])
def setup():
    return router
