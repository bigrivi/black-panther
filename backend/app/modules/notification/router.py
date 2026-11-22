from app.registrar import register_router

# Side effect: registers the event subscriber.
from . import handlers  # noqa: F401
from . import delivery  # noqa: F401 - registers notify.deliver
from .admin import rule_router, template_router
from .api import channel_router, router


@register_router("/notification", ["sys"])
def setup():
    return router


@register_router("/notification_rule", ["sys"])
def setup_rules():
    return rule_router


@register_router("/notification_template", ["sys"])
def setup_templates():
    return template_router


@register_router("/notification_channel", ["sys"])
def setup_channels():
    return channel_router
