from app.registrar import register_router

from .api import log_router, router


@register_router("/job", ["sys"])
def setup():
    return router


@register_router("/job_log", ["sys"])
def setup_log():
    return log_router
