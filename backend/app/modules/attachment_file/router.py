from app.registrar import register_router

from .api import router


@register_router("/attachment_file", ["attachment_file"])
def setup():
    return router
