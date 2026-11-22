"""Maintenance CLI: ``python -m app.cli <command>``.

Commands:
    sync-permissions  Insert resource/action rows for every declared permission.
    seed              Create the base data and the administrator account.
    gen module        Scaffold a dynamic CRUD module from a field spec.
    import-table      Generate a module from an existing database table.
"""

import argparse
import asyncio
import sys

from app.extensions import logger


async def _sync_permissions() -> int:
    # Importing the app registers every router, which is where the declared
    # permissions come from.
    import main  # noqa: F401
    from app.common.security.sync import sync_permissions
    from app.database.core import SessionLocal

    async with SessionLocal() as session:
        report = await sync_permissions(session)
    if report.changed:
        logger.info(f"Permissions synced: {report.describe()}")
    else:
        logger.info("Permissions already in sync")
    return 0


async def _seed() -> int:
    # Importing the app registers every router, which is where the declared
    # permissions come from.
    import main  # noqa: F401
    from app.config.settings import settings
    from app.database.core import SessionLocal, engine
    from app.database.seed import seed

    password = settings.INITIAL_ADMIN_PASSWORD
    if not password:
        logger.error(
            "INITIAL_ADMIN_PASSWORD is not set; refusing to create an admin account"
        )
        return 1
    try:
        async with SessionLocal() as session:
            report = await seed(session, password)
    except ValueError as exc:
        logger.error(str(exc))
        return 1
    finally:
        await engine.dispose()
    logger.info(f"Seed complete: {report.describe()}")
    return 0


def _gen_module(name: str, fields: str) -> int:
    from app.scaffold import create_module

    try:
        directory = create_module(name, fields)
    except (ValueError, FileExistsError) as exc:
        logger.error(str(exc))
        return 1
    logger.info(f"Created {directory}")
    logger.info(
        "Next steps:\n"
        f"  1. python -m app.cli sync-permissions   # registers {name}:* permissions\n"
        f"  2. grant {name}:list/create/edit/delete to the roles that need it\n"
        "  3. add labels for the new fields to frontend/public/locales/{en,zh}.json\n"
        "  4. restart the server; the module appears in the sidebar for users with"
        f" {name}:list"
    )
    return 0


async def _import_table(table: str, module: str | None, dry_run: bool) -> int:
    from app.database.core import engine
    from app.table_import import reflect_table, render_module, write_module

    try:
        spec = await reflect_table(table, module)
        directory = write_module(spec, dry_run=dry_run)
    except (ValueError, FileExistsError) as exc:
        logger.error(str(exc))
        return 1
    finally:
        await engine.dispose()

    for warning in spec.warnings:
        logger.warning(warning)
    if dry_run:
        for name, content in render_module(spec).items():
            print(f"# --- {directory / name}")
            print(content, end="" if content.endswith("\n") else "\n")
    else:
        logger.info(f"Created {directory}")
        logger.info(
            "Next steps:\n"
            f"  1. python -m app.cli sync-permissions   # registers {spec.module}:*\n"
            f"  2. grant {spec.module}:list/create/edit/delete to the roles that need it\n"
            "  3. restart the server; the module appears in the sidebar"
        )
    return 0


async def _worker() -> int:
    """Run the task worker loops until interrupted."""
    from app.config.settings import settings
    from app.modules.task_queue.worker import TaskWorker

    worker = TaskWorker()
    await worker.start(settings.TASK_CONCURRENCY)
    try:
        await asyncio.Event().wait()
    finally:
        await worker.stop()
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run the requested command.

    Args:
        argv: Argument list, defaults to ``sys.argv[1:]``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sync-permissions", help="insert missing resource/action rows")
    commands.add_parser("seed", help="create base data and the administrator account")
    commands.add_parser("worker", help="run the background task worker")
    gen = commands.add_parser("gen", help="scaffold code")
    gen_commands = gen.add_subparsers(dest="target", required=True)
    module = gen_commands.add_parser("module", help="create a dynamic CRUD module")
    module.add_argument("name", help="module name, also the permission resource")
    module.add_argument(
        "--fields",
        required=True,
        help='comma separated fields, e.g. "title:text,done:switch,owner:reference(user)"',
    )
    import_cmd = commands.add_parser(
        "import-table", help="generate a module from an existing table"
    )
    import_cmd.add_argument("table", help="table to reflect; never altered")
    import_cmd.add_argument(
        "--module", help="module name and permission resource; defaults to the table"
    )
    import_cmd.add_argument(
        "--dry-run",
        action="store_true",
        help="print the generated files instead of writing them",
    )
    args = parser.parse_args(argv)
    if args.command == "sync-permissions":
        return asyncio.run(_sync_permissions())
    if args.command == "seed":
        return asyncio.run(_seed())
    if args.command == "worker":
        try:
            return asyncio.run(_worker())
        except KeyboardInterrupt:
            return 0
    if args.command == "gen" and args.target == "module":
        return _gen_module(args.name, args.fields)
    if args.command == "import-table":
        return asyncio.run(_import_table(args.table, args.module, args.dry_run))
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
