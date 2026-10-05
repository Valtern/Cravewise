from datetime import UTC, datetime, timedelta
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.data.seed_catalog import load_catalog, seed_catalog
from app.models.accounts import Customer, CustomerSession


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


def test_daily_reference_migration_preserves_provenance_and_catalog(tmp_path, monkeypatch):
    from app.data.ingestion.parsers import Batch, parse_prices
    from app.data.ingestion.storage import stage_batch

    backend_dir = Path(__file__).resolve().parents[1]
    url = f"sqlite+pysqlite:///{(tmp_path / 'daily-references.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "0004_catalog_provenance")
        with Session(engine) as session, session.begin():
            seed_catalog(session, load_catalog())
            rows, _ = parse_prices(
                "taichung",
                [{"市場名稱": "第二市場", "訪價日期": "20261004", "胡蘿蔔": "60"}],
                datetime(2026, 10, 5, tzinfo=UTC),
            )
            stage_batch(session, Batch(prices=rows), dry_run=False)
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}

        def snapshot():
            with engine.connect() as connection:
                return {
                    table: sorted(
                        map(repr, connection.execute(text(f"SELECT * FROM {table}")).all())
                    )
                    for table in tables
                }

        before = snapshot()
        command.upgrade(config, "head")
        command.check(config)
        assert {"daily_price_references", "price_source_rows"} <= set(
            inspect(engine).get_table_names()
        )
        assert snapshot() == before
        command.downgrade(config, "0004_catalog_provenance")
        assert snapshot() == before
        command.upgrade(config, "head")
        command.check(config)
        assert snapshot() == before
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_preference_migration_preserves_preexisting_accounts_and_catalog(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    url = f"sqlite+pysqlite:///{(tmp_path / 'preferences-migration.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))
    engine = create_engine(url)
    tables = (
        "customers",
        "customer_sessions",
        "recipes",
        "ingredients",
        "ingredient_prices",
        "recipe_ingredients",
        "recipe_tags",
    )

    def snapshot():
        with engine.connect() as connection:
            return {
                table: sorted(map(repr, connection.execute(text(f"SELECT * FROM {table}")).all()))
                for table in tables
            }

    try:
        command.upgrade(config, "0002_customer_auth")
        with Session(engine) as db, db.begin():
            seed_catalog(db, load_catalog())
            customer = Customer(
                name="Existing customer",
                email="migration@example.com",
                password_hash="test-only-hash",
            )
            db.add(customer)
            db.flush()
            now = datetime.now(UTC)
            db.add(
                CustomerSession(
                    id="old-session",
                    customer_id=customer.id,
                    access_token_hash="a" * 64,
                    refresh_token_hash="b" * 64,
                    access_expires_at=now + timedelta(minutes=15),
                    expires_at=now + timedelta(days=30),
                )
            )
        before = snapshot()
        for revision in (
            "0003_customer_preferences",
            "0002_customer_auth",
            "0003_customer_preferences",
        ):
            if revision == "0002_customer_auth":
                command.downgrade(config, revision)
            else:
                command.upgrade(config, revision)
            assert snapshot() == before
            assert ("customer_preferences" in inspect(engine).get_table_names()) == (
                revision == "0003_customer_preferences"
            )
        command.upgrade(config, "head")
        command.check(config)
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM customer_preferences")) == 0
    finally:
        engine.dispose()
        get_settings.cache_clear()


def test_provenance_migration_preserves_all_existing_data(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    url = f"sqlite+pysqlite:///{(tmp_path / 'provenance.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "0003_customer_preferences")
        with Session(engine) as session, session.begin():
            seed_catalog(session, load_catalog())
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}

        def snapshot():
            with engine.connect() as connection:
                return {
                    table: sorted(
                        map(repr, connection.execute(text(f"SELECT * FROM {table}")).all())
                    )
                    for table in tables
                }

        before = snapshot()
        command.upgrade(config, "head")
        command.check(config)
        assert {"imported_recipes", "price_observations"} <= set(inspect(engine).get_table_names())
        assert snapshot() == before
        command.downgrade(config, "0003_customer_preferences")
        assert snapshot() == before
        assert "price_observations" not in inspect(engine).get_table_names()
        command.upgrade(config, "head")
        command.check(config)
    finally:
        engine.dispose()
        get_settings.cache_clear()
