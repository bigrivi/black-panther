from app.registrar import register_router

# Side effect: registers the background tasks.
from . import importer_tasks, tasks  # noqa: F401
from .api import router


@register_router("", ["sys"])
def setup():
    return router
