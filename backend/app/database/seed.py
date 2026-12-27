"""Seed the base data a fresh database needs to be usable.

Replaces the hand-maintained ``data.sql`` dump: every row is looked up by its
natural key first, so running the seed twice creates nothing twice and never
overwrites a row an administrator has since edited.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.common.model.link import RoleActionLink
from app.common.security.jwt import get_hashed_password
from app.common.security.sync import sync_permissions
from app.config.settings import settings
from app.modules.enum.item.models import EnumItem
from app.modules.enum.models import Enum as EnumModel
from app.modules.parameter.models import Parameter
from app.modules.resource.action.models import Action
from app.modules.role.models import Role
from app.modules.user.models import User, UserRoleLink

ADMIN_ROLE_CODE = "admin"
ADMIN_LOGIN_NAME = "admin"
GENDER_ENUM_KEY = "SYS_USER_GENDER"
REGISTER_USER_PARAMETER_KEY = "sys.account.register_user"

GENDER_ITEMS = [("Male", "male"), ("Female", "female")]


@dataclass
class SeedReport:
    """Rows created by one ``seed`` run."""

    created: list[str] = field(default_factory=list)

    def add(self, label: str) -> None:
        """Record a created row."""
        self.created.append(label)

    def describe(self) -> str:
        """One-line summary for logs."""
        return ", ".join(self.created) if self.created else "nothing to do"


async def _get_or_create_enum(session: AsyncSession, report: SeedReport) -> None:
    """Create the user-gender enum and its items."""
    gender_enum = await session.scalar(
        select(EnumModel).where(EnumModel.key == GENDER_ENUM_KEY)
    )
    if gender_enum is None:
        gender_enum = EnumModel(
            name="User Gender", key=GENDER_ENUM_KEY, description="User Gender"
        )
        session.add(gender_enum)
        await session.flush()
        report.add(f"enum {GENDER_ENUM_KEY}")

    existing = set(
        await session.scalars(
            select(EnumItem.value).where(EnumItem.enum_id == gender_enum.id)
        )
    )
    for sort, (name, value) in enumerate(GENDER_ITEMS, start=1):
        if value in existing:
            continue
        session.add(EnumItem(name=name, value=value, sort=sort, enum_id=gender_enum.id))
        report.add(f"enum_item {GENDER_ENUM_KEY}.{value}")


async def _get_or_create_parameters(session: AsyncSession, report: SeedReport) -> None:
    """Create the system parameters the application reads."""
    exists = await session.scalar(
        select(Parameter).where(Parameter.key == REGISTER_USER_PARAMETER_KEY)
    )
    if exists is not None:
        return
    session.add(
        Parameter(
            name="Enable user registration",
            key=REGISTER_USER_PARAMETER_KEY,
            value="1",
            description="",
            is_system=True,
        )
    )
    report.add(f"parameter {REGISTER_USER_PARAMETER_KEY}")


async def _get_or_create_admin_role(session: AsyncSession, report: SeedReport) -> Role:
    """Create the administrator role."""
    role = await session.scalar(select(Role).where(Role.code == ADMIN_ROLE_CODE))
    if role is not None:
        return role
    role = Role(name="Administrator", code=ADMIN_ROLE_CODE)
    session.add(role)
    await session.flush()
    report.add(f"role {ADMIN_ROLE_CODE}")
    return role


async def _grant_all_permissions(
    session: AsyncSession, role: Role, report: SeedReport
) -> None:
    """Give the administrator role every permission the code declares."""
    granted = set(
        await session.scalars(
            select(RoleActionLink.action_id).where(RoleActionLink.role_id == role.id)
        )
    )
    added = 0
    for action_id in await session.scalars(select(Action.id)):
        if action_id not in granted:
            session.add(RoleActionLink(role_id=role.id, action_id=action_id))
            added += 1
    if added:
        report.add(f"{added} grants for role {role.code}")


async def _get_or_create_admin_user(
    session: AsyncSession, role: Role, password: str, report: SeedReport
) -> None:
    """Create the administrator account and attach it to the admin role."""
    user = await session.scalar(select(User).where(User.login_name == ADMIN_LOGIN_NAME))
    if user is None:
        user = User(
            login_name=ADMIN_LOGIN_NAME,
            user_name=ADMIN_LOGIN_NAME,
            password=get_hashed_password(password),
            is_active=True,
            is_superuser=True,
        )
        session.add(user)
        await session.flush()
        report.add(f"user {ADMIN_LOGIN_NAME}")
    linked = await session.scalar(
        select(UserRoleLink).where(
            UserRoleLink.user_id == user.id, UserRoleLink.role_id == role.id
        )
    )
    if linked is None:
        session.add(UserRoleLink(user_id=user.id, role_id=role.id))
        report.add(f"user_role_link {ADMIN_LOGIN_NAME}->{role.code}")


async def seed(session: AsyncSession, admin_password: str) -> SeedReport:
    """Create the base enums, parameters, roles and the administrator account.

    Args:
        session: An open async session. The function commits.
        admin_password: Plain password for the administrator account. Only used
            when the account does not exist yet.

    Returns:
        The rows that were created.

    Raises:
        ValueError: If ``admin_password`` is empty or shorter than
            ``settings.PASSWORD_MIN_LENGTH``.
    """
    if len(admin_password) < settings.PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"INITIAL_ADMIN_PASSWORD must be at least "
            f"{settings.PASSWORD_MIN_LENGTH} characters"
        )
    report = SeedReport()
    await _get_or_create_enum(session, report)
    await _get_or_create_parameters(session, report)
    role = await _get_or_create_admin_role(session, report)
    await session.commit()
    # Permissions are declared by the registered routes, so they must be in the
    # database before they can be granted.
    await sync_permissions(session)
    await _grant_all_permissions(session, role, report)
    await _get_or_create_admin_user(session, role, admin_password, report)
    await _seed_modules(session, report)
    await session.commit()
    return report


async def _seed_modules(session: AsyncSession, report: SeedReport) -> None:
    """Run every manifest's own seed hook, dependencies first.

    A module seed must be idempotent: it runs on every ``seed`` invocation.
    """
    from app.module_spec import discover_modules, module_names, module_order

    specs = discover_modules()
    for name in module_order(specs, module_names()):
        spec = specs.get(name)
        if spec is None or spec.seed is None:
            continue
        if await spec.seed(session):
            report.add(f"module {name}")
