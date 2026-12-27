from app.registrar import register_router

from .api import router


@register_router("/login_log", ["sys"])
def setup():
    return router
