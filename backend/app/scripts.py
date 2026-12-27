"""Console script entry points for `uv run check` / `uv run test` / `uv run dev`."""

import subprocess
import sys


def check() -> None:
    """Run ruff lint and format check, exit non-zero on any failure."""
    lint = subprocess.call([sys.executable, "-m", "ruff", "check", "."])
    fmt = subprocess.call([sys.executable, "-m", "ruff", "format", "--check", "."])
    raise SystemExit(lint | fmt)


def test() -> None:
    """Run the pytest suite."""
    raise SystemExit(subprocess.call([sys.executable, "-m", "pytest"]))


def dev() -> None:
    """Start the FastAPI development server.

    The graceful-shutdown timeout matters: the notification SSE stream stays
    open as long as a browser tab is open, so an unbounded graceful shutdown
    hangs every reload forever. ``--reload-dir app`` also keeps test-file
    edits from triggering pointless restarts.
    """
    raise SystemExit(
        subprocess.call(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "main:app",
                "--port",
                "8000",
                "--reload",
                "--reload-dir",
                "app",
                "--timeout-graceful-shutdown",
                "5",
            ]
        )
    )
