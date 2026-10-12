"""Frozen source fixtures, never live acquisition or shared database writes."""

import gzip
import json
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.ingestion.mappings import CANONICAL
from app.data.promote_discovery_catalog import promote_discovery_catalog
from app.data.promote_quantity_estimates import promote_quantity_estimates
from app.data.recipe_quality import review_for
from app.models import Recipe
from app.services.semantic import fingerprint, recipe_text
from research.catalog_expansion.build_catalog import build
from research.phase1.snapshot import candidates, load

ROOT = Path(__file__).parents[1]
INPUTS = json.loads(
    gzip.decompress((ROOT / "research/catalog_expansion/review_inputs.json.gz").read_bytes())
)
BUNDLE = json.loads(gzip.decompress((ROOT / "app/data/expansion_catalog.json.gz").read_bytes()))


def test_expanded_index_covers_every_recipe_and_keeps_historical_vectors_exact():
    index = json.loads(gzip.decompress((ROOT / "app/data/semantic_vectors.json.gz").read_bytes()))
    frozen = json.loads(
        gzip.decompress((ROOT / "research/phase2/recipe_vectors.json.gz").read_bytes())
    )
    recipes = candidates(load(ROOT / "research/catalog_expansion/catalog_expanded.json.gz")[0])
    assert len(recipes) == 702
    assert {fingerprint(recipe_text(r)) for r in recipes} <= index["vectors"].keys()
    assert all(index["vectors"][k] == v for k, v in frozen["vectors"].items())


def test_expanded_ranking_diagnostics_reproduce_without_changing_historical_results():
    from research.catalog_expansion.ranking import run

    historical_path = ROOT / "research/phase2/results.json"
    historical = historical_path.read_bytes()
    assert run() == json.loads(
        (ROOT / "research/catalog_expansion/ranking.json").read_text("utf-8")
    )
    assert historical_path.read_bytes() == historical


def test_frozen_reviews_reproduce_catalog_hashes_identities_and_dispositions():
    bundle, identities, quality = build(INPUTS)
    assert bundle == BUNDLE
    assert identities == json.loads(
        (ROOT / "app/data/expansion_ingredients.json").read_text("utf-8")
    )
    assert quality == json.loads(
        (ROOT / "app/data/expansion_quality_reviews.json").read_text("utf-8")
    )
    assert sum(sum(counts.values()) for counts in bundle["audit"].values()) == 694
    assert len(bundle["recipes"]) == 395
    for row in bundle["recipes"]:
        data = row["data"]
        assert review_for(data) is not None
        assert data["license"]["url"] and data["license"]["attribution"]
        # Ragù has no named frontmatter author; its repository contributors are
        # credited without inventing a named or professional author.
        assert data["original_source"]["author"] or data["external_id"] == "ragu"
        assert "\ufffd" not in data["instructions"]
        assert all(i["canonical"] in CANONICAL and i["original"] for i in data["ingredients"])


def test_methods_keep_both_preparation_sections_and_nested_actions():
    recipes = {r["data"]["external_id"]: r["data"] for r in BUNDLE["recipes"]}
    borscht = recipes["modern-borscht"]["instructions"]
    assert "## Prep Directions" in borscht and "## Cooking Directions" in borscht
    assert "Simmer for 2 minutes uncovered" in borscht
    alfredo = recipes["shrimp-fettuccine-alfredo"]["instructions"]
    assert "### Preparing the Pasta (10-20 minutes)" in alfredo
    assert "### Preparing the Alfredo Sauce (7-10 minutes)" in alfredo
    # Flattening every sentence or dropping the tail section would fail this.
    original = recipes["shrimp-fettuccine-alfredo"]["original_source"]["raw_markdown"]
    last_action = [
        s
        for s in original.splitlines()
        if s.strip().startswith(("1.", "2.", "3.", "4.", "5.", "6."))
    ][-1]
    assert last_action.split(". ", 1)[-1] in alfredo


def test_expansion_promotes_once_without_generating_prices_and_retains_unknown_amounts():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db, db.begin():
            assert promote_discovery_catalog(db, bundle=BUNDLE)["recipes_added"] == 395
            assert db.scalar(select(Recipe.id)) is None
            result = promote_discovery_catalog(db, bundle=BUNDLE, dry_run=False)
            assert result["prices_added"] == 0 and result["existing_recipes_changed"] == 0
            db.flush()
            promote_quantity_estimates(db, dry_run=False)
            db.flush()
            assert promote_discovery_catalog(db, bundle=BUNDLE, dry_run=False)["recipes_added"] == 0
            assert promote_quantity_estimates(db)["recipes_updated"] == 0
            recipe = db.scalar(select(Recipe).where(Recipe.name == "Ukrainian Borscht"))
            assert "chicken stock" not in recipe.import_record.data["quantity_estimates"]
            assert (
                next(i for i in recipe.ingredients if i.ingredient.name == "chicken stock").quantity
                is None
            )
    finally:
        engine.dispose()
