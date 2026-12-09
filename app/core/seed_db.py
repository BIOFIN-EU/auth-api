from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Permission, Role

DEFAULT_ROLES = [
    {"name": "admin", "description": "Administrator role"},
    {"name": "user", "description": "Standard user role"},
    {"name": "intermediary_manager", "description": "Adds, edits and deletes intermediaries"},
]

DEFAULT_PERMISSIONS = [
    {
        "name": "users:read",
        "description": "Read users",
    },
    {
        "name": "users:write",
        "description": "Create/update users",
    },
    {
        "name": "roles:read",
        "description": "Read roles",
    },
    {
        "name": "roles:write",
        "description": "Create/update roles",
    },
    {
        "name": "permissions:read",
        "description": "Read permissions",
    },
    {
        "name": "permissions:write",
        "description": "Create/update permissions",
    },
    {
        "name": "intermediaries:write",
        "description": "Add, edit and delete intermediaries",
    },
]

# Permissions held by roles other than admin (admin holds every permission).
ROLE_PERMISSIONS = {
    "intermediary_manager": ["intermediaries:write"],
}


# Roles that used to be seeded here but describe someone's part in a
# project, which physical-api records per project: retired (deleted_at).
RETIRED_ROLES = ("borrower", "funder", "intermediary")


async def seed_db(session: AsyncSession) -> None:
    await seed_roles(session)
    await seed_permissions(session)
    await session.flush()
    await retire_roles(session)
    await grant_admin_every_permission(session)
    await grant_role_permissions(session)
    await session.commit()


async def retire_roles(session: AsyncSession) -> None:
    roles = (await session.execute(
        select(Role).where(Role.name.in_(RETIRED_ROLES), Role.deleted_at.is_(None))
    )).scalars().all()
    for role in roles:
        role.deleted_at = datetime.now(timezone.utc)


async def grant_admin_every_permission(session: AsyncSession) -> None:
    admin = (await session.execute(select(Role).where(Role.name == "admin"))).scalar_one_or_none()
    if admin is None:
        return
    held = {permission.name for permission in admin.permissions}
    for permission in (await session.execute(select(Permission))).scalars().all():
        if permission.name not in held:
            admin.permissions.append(permission)


async def grant_role_permissions(session: AsyncSession) -> None:
    for role_name, permission_names in ROLE_PERMISSIONS.items():
        role = (await session.execute(select(Role).where(Role.name == role_name))).scalar_one_or_none()
        if role is None:
            continue
        held = {permission.name for permission in role.permissions}
        for permission in (await session.execute(
            select(Permission).where(Permission.name.in_(permission_names))
        )).scalars().all():
            if permission.name not in held:
                role.permissions.append(permission)


async def seed_roles(session: AsyncSession) -> None:
    for role_data in DEFAULT_ROLES:
        result = await session.execute(
            select(Role).where(Role.name == role_data["name"])
        )
        existing_role = result.scalar_one_or_none()

        if existing_role is None:
            session.add(Role(**role_data))


async def seed_permissions(session: AsyncSession) -> None:
    for permission_data in DEFAULT_PERMISSIONS:
        result = await session.execute(
            select(Permission).where(Permission.name == permission_data["name"])
        )
        existing_permission = result.scalar_one_or_none()

        if existing_permission is None:
            session.add(Permission(**permission_data))