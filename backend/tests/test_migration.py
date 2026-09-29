from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from app.core.config import get_settings


def test_initial_migration_creates_catalog_tables(tmp_path: Path, monkeypatch) -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    database_path = tmp_path / "catalog.db"
    url = f"sqlite+pysqlite:///{database_path.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))

    try:
        command.upgrade(config, "head")
        command.check(config)
        engine = create_engine(url)
        try:
            names = set(inspect(engine).get_table_names())
            assert {
                "recipes",
                "ingredients",
                "recipe_ingredients",
                "ingredient_prices",
                "recipe_tags",
            } <= names
        finally:
            engine.dispose()
        command.downgrade(config, "base")
    finally:
        get_settings.cache_clear()
