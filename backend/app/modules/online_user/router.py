from app.registrar import register_router

from .api import router


@register_router("/online_user", ["sys"])
def setup():
    return router
