from app.registrar import register_router

from .api import router


@register_router("/custom_field", ["sys"])
def setup():
    return router
