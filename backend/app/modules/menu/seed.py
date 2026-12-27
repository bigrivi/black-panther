"""Default sidebar menu rows (RuoYi-style sys_menu seed).

Inserted once by ``python -m app.cli seed`` when the table is empty; after
that the rows belong to the Menu management page.
"""

from better_crud import get_crud_routes
from sqlalchemy import select

from app.config.settings import settings

from .models import Menu

# (name, label_key, icon, path, resource_key) under the System parent.
SYSTEM_CHILDREN = (
    ("user", "menus.system.user", "Person", "/users"),
    ("role", "menus.system.role", "AdminPanelSettings", "/roles"),
    ("position", "menus.system.position", "Badge", "/positions"),
    ("department", "menus.system.department", "AccountTree", "/departments"),
    ("resource", "menus.system.resource", "Storage", "/resources"),
    ("policy", "menus.system.policy", "Policy", "/policy"),
    ("enum", "menus.system.enum", "Category", "/enums"),
    ("parameter", "menus.system.parameterSetting", "Tune", "/parameters"),
    ("login_log", "menus.system.loginLog", "Login", "/login-logs"),
    ("operation_log", "menus.system.operationLog", "ReceiptLong", "/operation-logs"),
    ("audit_log", "menus.system.auditLog", "FactCheck", "/audit-logs"),
    ("online_user", "menus.system.onlineUser", "People", "/online-users"),
    ("attachment_file", "menus.system.attachment", "FolderOpen", "/attachments"),
    ("job", "menus.system.job", "Schedule", "/jobs"),
    ("announcement", "menus.system.announcement", "Campaign", "/announcements"),
    ("monitor", "menus.system.monitor", "MonitorHeart", "/monitor"),
    ("menu", "menus.menu", "MenuBook", "/menu"),
)

BUSINESS_ICONS = {
    "custom_field": "Extension",
    "event": "Event",
    "notification_rule": "Rule",
    "notification_template": "Subject",
    "toy": "Toys",
}


async def seed_menu(session) -> bool:
    """Insert the default menu tree once.

    Returns:
        True when rows were inserted.
    """
    existing = await session.scalar(select(Menu.id).limit(1))
    if existing is not None:
        return False

    system = Menu(
        name="system_manager",
        label_key="menus.system",
        icon="Settings",
        sort=10,
    )
    business = Menu(
        name="business_modules",
        label_key="menus.business",
        icon="GridView",
        sort=20,
    )
    session.add_all([system, business])
    await session.flush()

    sort = 10
    for name, label_key, icon, path in SYSTEM_CHILDREN:
        session.add(
            Menu(
                name=name,
                label_key=label_key,
                icon=icon,
                path=path,
                sort=sort,
                resource_key=name,
                parent_id=system.id,
            )
        )
        sort += 10

    features = sorted(
        {
            route[2].feature
            for route in get_crud_routes()
            if route[2].feature not in settings.SYSTEM_MODULES
            and route[2].feature != "menu"
        }
    )
    sort = 10
    for feature in features:
        session.add(
            Menu(
                name=feature,
                label_key=f"{feature}.title",
                icon=BUSINESS_ICONS.get(feature, "Widgets"),
                path=f"/{feature}",
                sort=sort,
                resource_key=feature,
                parent_id=business.id,
            )
        )
        sort += 10
    await session.flush()
    return True
