from app.registrar import register_router

from .api import router


@register_router("/api_token", ["sys"])
def setup():
    return router
