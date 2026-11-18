"""Maintenance CLI: ``python -m app.cli <command>``.

Commands:
    sync-permissions  Insert resource/action rows for every declared permission.
"""

import argparse
import asyncio
import sys

from app.database.core import SessionLocal
from app.extensions import logger


async def _sync_permissions() -> int:
    # Importing the app registers every router, which is where the declared
    # permissions come from.
    import main  # noqa: F401
    from app.common.security.sync import sync_permissions

    async with SessionLocal() as session:
        report = await sync_permissions(session)
    if report.changed:
        logger.info(f"Permissions synced: {report.describe()}")
    else:
        logger.info("Permissions already in sync")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and run the requested command.

    Args:
        argv: Argument list, defaults to ``sys.argv[1:]``.

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    parser.add_argument(
        "command",
        choices=["sync-permissions"],
        help="sync-permissions: insert missing resource/action rows",
    )
    args = parser.parse_args(argv)
    if args.command == "sync-permissions":
        return asyncio.run(_sync_permissions())
    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
