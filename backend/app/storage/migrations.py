"""Apply schema changes without destructive local resets.

The initial schema is stamped as Alembic revision 0001 on a new install. Future
additive changes should use explicit Alembic revisions.

Usage (from the repository root):
  .venv/Scripts/python.exe -m alembic -c backend/alembic.ini revision --autogenerate -m "description"
  .venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
"""

from pathlib import Path

from alembic.config import Config

from alembic import command


def migrate(database_url: str) -> None:
    """Run pending additive migrations using the synchronous SQLite driver."""
    root = Path(__file__).parents[2]
    configuration = Config(str(root / "alembic.ini"))
    configuration.set_main_option("script_location", str(root / "alembic"))
    configuration.set_main_option(
        "sqlalchemy.url", database_url.replace("sqlite+aiosqlite:///", "sqlite:///")
    )
    command.upgrade(configuration, "head")


def stamp_initial(database_url: str) -> None:
    root = Path(__file__).parents[2]
    configuration = Config(str(root / "alembic.ini"))
    configuration.set_main_option("script_location", str(root / "alembic"))
    configuration.set_main_option(
        "sqlalchemy.url", database_url.replace("sqlite+aiosqlite:///", "sqlite:///")
    )
    command.stamp(configuration, "0001_initial")
