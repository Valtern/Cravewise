"""Frozen real-source addition; no live acquisition, database or inference."""

import gzip
import json
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.promote_discovery_catalog import load_bundle, promote_discovery_catalog
from app.models import IngredientPrice, Recipe
from app.services.semantic import INDEX_PATH, fingerprint, recipe_text
from research.asian_catalog.build_catalog import HERE, build


def test_frozen_source_reviews_reproduce_all_three_activation_manifests():
    inputs = json.loads(gzip.decompress((HERE / "review_inputs.json.gz").read_bytes()))
    bundle, ingredients, quality = build(inputs)
    data = Path(__file__).parents[1] / "app/data"
    assert bundle == load_bundle("asian")
    assert ingredients == json.loads((data / "asian_ingredients.json").read_text("utf-8"))
    assert quality == json.loads((data / "asian_quality_reviews.json").read_text("utf-8"))
    assert {r["data"]["cuisine"] for r in bundle["recipes"]} == {"Japanese", "Korean", "Chinese"}
    assert any(r["status"] == "held" for r in inputs["decisions"])


def test_real_addition_is_idempotent_and_preserves_existing_recipe_and_prices():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        previous = Recipe(name="Existing test recipe", instructions="Keep this source intact.")
        session.add(previous)
        session.flush()
        bundle = load_bundle("asian")
        dry = promote_discovery_catalog(session, bundle=bundle)
        assert dry["recipes_added"] == len(bundle["recipes"])
        assert session.scalar(select(func.count()).select_from(Recipe)) == 1
        written = promote_discovery_catalog(session, bundle=bundle, dry_run=False)
        assert written["recipes_added"] == len(bundle["recipes"])
        assert previous.instructions == "Keep this source intact."
        assert session.scalar(select(func.count()).select_from(IngredientPrice)) == 0
        assert (
            promote_discovery_catalog(session, bundle=bundle, dry_run=False)["recipes_added"] == 0
        )
    engine.dispose()


def test_every_accepted_asian_recipe_has_a_current_semantic_vector():
    index = json.loads(gzip.decompress(INDEX_PATH.read_bytes()))
    for record in load_bundle("asian")["recipes"]:
        data = record["data"]
        recipe = SimpleNamespace(
            name=data["name"],
            instructions=data["instructions"],
            ingredients=[
                SimpleNamespace(ingredient=SimpleNamespace(normalized_name=r["canonical"]))
                for r in data["ingredients"]
            ],
        )
        assert fingerprint(recipe_text(recipe)) in index["vectors"], data["external_id"]
