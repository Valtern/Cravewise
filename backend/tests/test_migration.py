from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import MetaData, create_engine, inspect, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.data.seed_catalog import load_catalog
from app.models.accounts import Customer, CustomerSession


def test_nullable_budget_migration_preserves_values_and_guards_downgrade(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    url = f"sqlite+pysqlite:///{(tmp_path / 'no-limit.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(backend_dir / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "0006_reviewed_real_catalog")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO customers (id, name, email, password_hash) "
                    "VALUES (1, 'Fixture', 'fixture@example.com', 'test-only')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO customer_preferences (customer_id, pantry, budget, restrictions) "
                    "VALUES (1, '[]', 300, '[]')"
                )
            )
        command.upgrade(config, "head")
        command.check(config)
        with engine.begin() as connection:
            assert connection.scalar(text("SELECT budget FROM customer_preferences")) == 300
            connection.execute(text("UPDATE customer_preferences SET budget = NULL"))
        with pytest.raises(ValueError, match="Resolve No limit"):
            command.downgrade(config, "0006_reviewed_real_catalog")
        with engine.begin() as connection:
            assert connection.scalar(text("SELECT budget FROM customer_preferences")) is None
            connection.execute(text("UPDATE customer_preferences SET budget = 0"))
        command.downgrade(config, "0006_reviewed_real_catalog")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT budget FROM customer_preferences")) == 0
    finally:
        engine.dispose()
        get_settings.cache_clear()


def seed_legacy_catalog(session):
    """Insert the fixture into the schema under test, without today's ORM columns."""
    metadata = MetaData()
    metadata.reflect(bind=session.connection())
    tables = metadata.tables
    catalog = load_catalog()
    ids = {}
    for item in catalog.ingredients:
        result = session.execute(
            tables["ingredients"].insert().values(name=item.name, normalized_name=item.name)
        )
        ids[item.name] = result.inserted_primary_key[0]
    for item in catalog.prices:
        fields = item.model_dump(exclude={"ingredient"})
        session.execute(
            tables["ingredient_prices"]
            .insert()
            .values(ingredient_id=ids[item.ingredient], **fields)
        )
    for item in catalog.recipes:
        result = session.execute(
            tables["recipes"].insert().values(**item.model_dump(exclude={"ingredients", "tags"}))
        )
        recipe_id = result.inserted_primary_key[0]
        for ingredient in item.ingredients:
            session.execute(
                tables["recipe_ingredients"]
                .insert()
                .values(
                    recipe_id=recipe_id,
                    ingredient_id=ids[ingredient.ingredient],
                    quantity=ingredient.quantity,
                    unit=ingredient.unit,
                    is_optional=False,
                )
            )
        for tag in item.tags:
            session.execute(tables["recipe_tags"].insert().values(recipe_id=recipe_id, name=tag))


def legacy_snapshot(engine, tables):
    columns = {table: [c["name"] for c in inspect(engine).get_columns(table)] for table in tables}

    def snapshot():
        with engine.connect() as connection:
            return {
                table: sorted(
                    map(
                        repr,
                        connection.execute(text(f"SELECT {', '.join(names)} FROM {table}")).all(),
                    )
                )
                for table, names in columns.items()
            }

    return snapshot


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


def test_unknown_recipe_values_survive_and_block_lossy_downgrade(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'unknown-values.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "head")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO recipes (name, instructions, is_active) "
                    "VALUES ('Source recipe', 'Preserved method', true)"
                )
            )
            connection.execute(
                text("INSERT INTO ingredients (name, normalized_name) VALUES ('salt', 'salt')")
            )
            connection.execute(
                text(
                    "INSERT INTO recipe_ingredients "
                    "(recipe_id, ingredient_id, quantity, unit, source_measure, is_optional) "
                    "VALUES (1, 1, NULL, 'g', 'Salt to taste', false)"
                )
            )
        with pytest.raises(ValueError, match="explicitly retired"):
            command.downgrade(config, "0005_daily_price_references")
        with engine.connect() as connection:
            assert connection.execute(text("SELECT prep_minutes, servings FROM recipes")).one() == (
                None,
                None,
            )
            assert connection.execute(
                text("SELECT quantity, source_measure FROM recipe_ingredients")
            ).one() == (None, "Salt to taste")
    finally:
        engine.dispose()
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
            seed_legacy_catalog(session)
            rows, _ = parse_prices(
                "taichung",
                [{"市場名稱": "第二市場", "訪價日期": "20261004", "胡蘿蔔": "60"}],
                datetime(2026, 10, 5, tzinfo=UTC),
            )
            stage_batch(session, Batch(prices=rows), dry_run=False)
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}

        snapshot = legacy_snapshot(engine, tables)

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
            seed_legacy_catalog(db)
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
            seed_legacy_catalog(session)
        tables = set(inspect(engine).get_table_names()) - {"alembic_version"}

        snapshot = legacy_snapshot(engine, tables)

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
