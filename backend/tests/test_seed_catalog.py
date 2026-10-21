from collections import Counter

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.seed_catalog import (
    SOURCE,
    Catalog,
    check_development_target,
    load_catalog,
    seed_catalog,
    validate_catalog,
)
from app.main import create_app
from app.models import Ingredient, IngredientPrice, Recipe, RecipeIngredient, RecipeTag


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


@pytest.fixture
def engine(tmp_path):
    engine = create_engine(f"sqlite+pysqlite:///{(tmp_path / 'catalog.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def counts(session):
    return tuple(
        session.scalar(select(func.count()).select_from(model))
        for model in (Recipe, Ingredient, IngredientPrice, RecipeIngredient, RecipeTag)
    )


def test_fixture_has_useful_constraint_and_pantry_coverage(catalog):
    tags = Counter(tag for recipe in catalog.recipes for tag in recipe.tags)
    assert len(catalog.recipes) == 100
    assert len({item.name for item in catalog.ingredients}) == len(catalog.ingredients)
    assert {price.ingredient for price in catalog.prices} == {
        item.ingredient for recipe in catalog.recipes for item in recipe.ingredients
    }
    assert all(recipe.source == SOURCE for recipe in catalog.recipes)
    for tag, minimum in {
        "vegetarian": 20,
        "vegan": 10,
        "contains-pork": 10,
        "contains-seafood": 10,
        "contains-dairy": 10,
        "contains-chicken": 10,
        "contains-beef": 10,
        "contains-egg": 5,
        "contains-peanut": 5,
        "contains-soy": 5,
        "contains-gluten": 5,
    }.items():
        assert tags[tag] >= minimum
    assert sum(len(recipe.ingredients) <= 6 for recipe in catalog.recipes) >= 20
    assert {item.unit for item in catalog.ingredients} == {"g", "ml", "piece"}


@pytest.mark.parametrize(
    "problem",
    [
        "count",
        "recipe_name",
        "ingredient_name",
        "missing_price",
        "unknown_ingredient",
        "quantity",
        "unit",
        "price",
        "currency",
        "source",
        "tags",
        "diet",
        "timestamp",
    ],
)
def test_invalid_fixture_fails_before_insertion(catalog, problem):
    data = catalog.model_dump(mode="json")
    if problem == "count":
        data["recipes"].pop()
    elif problem == "recipe_name":
        data["recipes"][1]["name"] = data["recipes"][0]["name"].upper()
    elif problem == "ingredient_name":
        data["ingredients"][1]["name"] = data["ingredients"][0]["name"]
    elif problem == "missing_price":
        data["prices"].pop()
    elif problem == "unknown_ingredient":
        data["recipes"][0]["ingredients"][0]["ingredient"] = "unknown vegetable"
    elif problem == "quantity":
        data["recipes"][0]["ingredients"][0]["quantity"] = "0"
    elif problem == "unit":
        data["recipes"][0]["ingredients"][0]["unit"] = "ml"
    elif problem == "price":
        data["prices"][0]["estimated_price"] = "-1"
    elif problem == "currency":
        data["prices"][0]["currency"] = "USD"
    elif problem == "source":
        data["recipes"][0]["source"] = ""
    elif problem == "tags":
        data["recipes"][0]["tags"].append("invented-tag")
    elif problem == "diet":
        data["recipes"][0]["tags"].append("vegan")
    else:
        data["prices"][0]["observed_at"] = "2026-09-30T00:00:00"
    with pytest.raises(ValueError):
        validate_catalog(Catalog.model_validate(data))


def test_seed_is_idempotent_and_existing_api_reads_all_recipes(engine, catalog):
    with Session(engine) as session, session.begin():
        assert seed_catalog(session, catalog) == 100
    with Session(engine) as session, session.begin():
        first = counts(session)
        assert first == (
            100,
            len(catalog.ingredients),
            len(catalog.prices),
            sum(len(recipe.ingredients) for recipe in catalog.recipes),
            sum(len(recipe.tags) for recipe in catalog.recipes),
        )
        assert seed_catalog(session, catalog) == 0
        assert counts(session) == first

    app = create_app(Settings(_env_file=None, database_url=None))

    def test_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    response = TestClient(app).get("/api/v1/recipes?limit=100")
    assert response.status_code == 200
    assert len(response.json()) == 100
    assert {item["name"] for item in response.json()} == {item.name for item in catalog.recipes}


def test_seed_preserves_unrelated_data_and_rolls_back_on_drift(engine, catalog):
    with Session(engine) as session, session.begin():
        session.add(
            Recipe(
                name="User recipe",
                prep_minutes=10,
                servings=1,
                instructions="User content",
                source="user",
            )
        )
        seed_catalog(session, catalog)
    with Session(engine) as session, session.begin():
        recipe = session.scalar(select(Recipe).where(Recipe.source == SOURCE))
        recipe.instructions = "Manually edited content"
        # Remove one reference to force a pending insert before drift is detected.
        session.delete(session.scalar(select(IngredientPrice)))
    with Session(engine) as session:
        before = counts(session)
    with pytest.raises(ValueError, match="differs"):
        with Session(engine) as session, session.begin():
            seed_catalog(session, catalog)
    with Session(engine) as session:
        assert counts(session) == before
        assert session.scalar(select(Recipe).where(Recipe.source == "user")).instructions == (
            "User content"
        )


def test_postgres_seed_requires_matching_host_and_tls():
    url = "postgresql+psycopg://user:password@dev.example/db?sslmode=require"
    with pytest.raises(ValueError, match="expected-host"):
        check_development_target(url, None)
    with pytest.raises(ValueError, match="expected-host"):
        check_development_target(url, "production.example")
    with pytest.raises(ValueError, match="TLS"):
        check_development_target("postgresql://user:password@dev.example/db", "dev.example")
    check_development_target(url, "dev.example")
    check_development_target("sqlite+pysqlite:///:memory:", None)
