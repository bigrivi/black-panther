from app.registrar import register_router

from .api import router, store_router


@register_router("/dashboard", ["sys"])
def setup():
    return router


@register_router("/dashboards", ["dashboard"])
def setup_store():
    return store_router
