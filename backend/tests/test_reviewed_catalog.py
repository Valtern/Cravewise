"""Pinned cookbook promotion and expanded pantry through the normal offline API."""

from copy import deepcopy
from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_session
from app.core.settings import Settings
from app.data.ingestion.mappings import REVIEWED_RECIPES
from app.data.ingestion.parsers import Batch
from app.data.ingestion.storage import Promotion, promote, stage_batch
from app.data.price_sync import pricing_coverage
from app.data.promote_reviewed_catalog import promote_reviewed_catalog
from app.data.seed_catalog import load_catalog, seed_catalog
from app.main import create_app
from app.models import ImportedRecipe, Ingredient, Recipe


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        seed_catalog(session, load_catalog())
    yield engine
    engine.dispose()


def test_catalog_dry_run_then_idempotent_promotion(db):
    with Session(db) as session, session.begin():
        result = promote_reviewed_catalog(session)
        assert (result["ingredients_added"], result["recipes_added"]) == (19, 2)
        assert session.scalar(select(func.count()).select_from(Ingredient)) == 74
        assert session.scalar(select(func.count()).select_from(ImportedRecipe)) == 0
        promote_reviewed_catalog(session, dry_run=False)
    with Session(db) as session, session.begin():
        result = promote_reviewed_catalog(session, dry_run=False)
        assert (
            result["ingredients_added"],
            result["recipes_added"],
            result["synthetic_prices_added"],
        ) == (0, 0, 0)
        assert session.scalar(select(func.count()).select_from(Ingredient)) == 93
        assert session.scalar(select(func.count()).select_from(Recipe)) == 102
        required = pricing_coverage(session, datetime(2026, 10, 6, tzinfo=UTC))
        pantry = pricing_coverage(session, datetime(2026, 10, 6, tzinfo=UTC), pantry=True)
        assert required["required_ingredient_unit_pairs"] == 76
        assert pantry["required_ingredient_unit_pairs"] == 93


@pytest.mark.parametrize("write", [False, True])
def test_rights_validation_precedes_any_recipe_mutation(db, write):
    records = deepcopy(REVIEWED_RECIPES["recipes"])
    records[1]["data"]["license"] = {}
    with Session(db) as session, session.begin():
        stage_batch(session, Batch([r["data"] for r in records]), dry_run=False)
        session.flush()
        selection = Promotion(recipes=[r["review"] for r in records])
        with pytest.raises(ValueError, match="license URL required"):
            promote(session, selection, dry_run=not write)
        assert session.scalar(select(func.count()).select_from(Recipe)) == 100
        assert session.scalar(select(func.count()).select_from(Ingredient)) == 74


def test_uncertainty_cannot_be_removed_by_promotion_review(db):
    records = deepcopy(REVIEWED_RECIPES["recipes"])
    records[0]["review"]["uncertain_restrictions"] = []
    with Session(db) as session, session.begin():
        stage_batch(session, Batch([r["data"] for r in records]), dry_run=False)
        session.flush()
        with pytest.raises(ValueError, match="restriction uncertainty"):
            promote(session, Promotion(recipes=[r["review"] for r in records]))


def test_real_recipes_pantry_attribution_restrictions_and_zero_http(db):
    with Session(db) as session, session.begin():
        promote_reviewed_catalog(session, dry_run=False)
    app = create_app(Settings(_env_file=None, database_url=None))

    def session_override():
        with Session(db) as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    with TestClient(app) as client, patch("urllib.request.urlopen", side_effect=AssertionError):
        response = client.get("/api/v1/ingredients")
        assert response.status_code == 200
        pantry = response.json()
        assert len(pantry) == 93
        assert sum(i["name"] == "silken tofu" for i in pantry) == 1
        real_ingredients = {
            "dark chocolate",
            "tofu",
            "silken tofu",
            "egg",
            "cream",
            "sugar",
            "water",
        }
        request = {
            "budget": "1000",
            "recipe_scope": "dessert",
            "available_ingredients": [],
            "limit": 100,
            "excluded_ingredients": sorted({i["name"] for i in pantry} - real_ingredients),
        }
        result = client.post("/api/v1/recommendations", json=request)
        assert result.status_code == 200
        real = [r for r in result.json()["recommendations"] if r["attribution"]]
        assert {r["name"] for r in real} == {"Tofu Chocolate Mousse", "Chocolate Mousse"}
        without_tofu = client.post(
            "/api/v1/recommendations",
            json=request | {"excluded_ingredients": [*request["excluded_ingredients"], "tofu"]},
        )
        assert without_tofu.status_code == 200
        assert [r["name"] for r in without_tofu.json()["recommendations"] if r["attribution"]] == [
            "Chocolate Mousse"
        ]
        chocolate = next(r for r in real if r["name"] == "Chocolate Mousse")
        assert "4–6 hours" in chocolate["description"]
        assert "German Wikibooks" in chocolate["instructions"]
        credit = chocolate["attribution"]
        assert credit["license_url"] == "https://creativecommons.org/licenses/by-sa/4.0/"
        assert credit["revision_id"] == "4587252"
        assert credit["additional_source_url"].startswith("https://de.wikibooks.org/")
        assert all(
            i["pricing"]["evidence_class"] == "synthetic"
            for r in real
            for i in r["missing_ingredients"]
        )
        for restriction in ("dairy", "soy", "vegan"):
            restricted = client.post(
                "/api/v1/recommendations",
                json=request
                | {
                    "restrictions": [restriction],
                },
            ).json()
            assert not any(r["attribution"] for r in restricted["recommendations"])
