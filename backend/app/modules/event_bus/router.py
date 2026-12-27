from app.registrar import register_router

from .api import router


@register_router("/event_outbox", ["sys"])
def setup():
    return router
