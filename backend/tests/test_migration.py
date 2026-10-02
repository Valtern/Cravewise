from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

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


def test_auth_upgrade_downgrade_reupgrade_preserves_existing_catalog(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    url = f"sqlite+pysqlite:///{(tmp_path / 'auth-migration.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "0001_initial_catalog")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO ingredients (id, name, normalized_name) VALUES (1, 'rice', 'rice')"
                )
            )
        command.upgrade(config, "head")
        command.check(config)
        assert {"customers", "customer_sessions"} <= set(inspect(engine).get_table_names())
        assert "customer_preferences" in inspect(engine).get_table_names()
        command.downgrade(config, "0002_customer_auth")
        assert "customer_preferences" not in inspect(engine).get_table_names()
        assert "customers" in inspect(engine).get_table_names()
        command.upgrade(config, "head")
        command.check(config)
        command.downgrade(config, "0001_initial_catalog")
        assert "customers" not in inspect(engine).get_table_names()
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT name FROM ingredients WHERE id = 1")) == "rice"
        command.upgrade(config, "head")
        command.check(config)
    finally:
        engine.dispose()
        get_settings.cache_clear()
