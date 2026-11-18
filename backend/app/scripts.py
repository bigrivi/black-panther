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
    """Start the FastAPI development server."""
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "fastapi", "dev", "main.py", "--port", "8081"]
        )
    )
