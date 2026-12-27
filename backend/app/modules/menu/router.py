from app.registrar import register_router

from .api import router, tree_router


# The tree router registers first so GET /menu/tree wins over the CRUD
# routes' /{id} pattern in the main router.
@register_router("/menu", ["sys"])
def setup_tree():
    return tree_router


@register_router("/menu", ["sys"])
def setup():
    return router
