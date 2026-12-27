from app.registrar import register_router

from .api import router


@register_router("/operation_log", ["sys"])
def setup():
    return router
