"""Small source-shaped fixtures; acquisition and shared databases are never used."""

import gzip
import json
from copy import deepcopy

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.recipe_quality import POLICY
from app.data import promote_discovery_catalog as activation
from app.data import recipe_quality
from app.data.ingestion import mappings
from app.data.ingestion.parsers import digest
from app.models import ImportedRecipe, IngredientPrice, Recipe


def candidate(*, canonical="rice", tags=(), cuisine="Japanese", animal_constituents=None):
    data = {
        "source": "maff",
        "external_id": "fixture-rice",
        "source_url": "https://example.org/source/rice",
        "fetched_at": "2026-10-15T00:00:00+00:00",
        "name": "Source rice preparation",
        "cuisine": cuisine,
        "instructions": "1. Cook the rice.\n2. Serve warm.",
        "semantic_metadata": {"native_title": "ご飯", "cuisines": ["Japanese"]},
        "original_source": {"method": "ご飯を炊く。", "edition": "fixture-only"},
        "license": {
            "name": "Source publication policy",
            "url": "https://example.org/source/policy",
            "attribution": "Source institution and credited contributor",
            "changes": "Structured numbered cooking actions; source evidence retained.",
        },
        "issues": [],
        "ingredients": [
            {
                "canonical": canonical,
                "original": "Source ingredient expression",
                "unit": "g",
                "quantity": None,
                "source_measure": "適量 / as needed",
                "quantity_policy": "source-measure-pantry-required",
            }
        ],
    }
    if animal_constituents is not None:
        data["ingredients"][0]["animal_constituents"] = animal_constituents
    data["content_hash"] = digest(data)
    review = {
        "source": data["source"],
        "external_id": data["external_id"],
        "content_hash": data["content_hash"],
        "servings": 2,
        "prep_minutes": None,
        "tags": list(tags),
        "restrictions_reviewed": True,
        "rights_reviewed": True,
        "rights_review_note": "Source policy URL and institution credit recorded.",
    }
    return {"data": data, "review": review}


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as session, session.begin():
            yield session
    finally:
        engine.dispose()


def test_additional_identity_manifest_preserves_metadata_and_existing_vocabulary(
    tmp_path, monkeypatch
):
    original = deepcopy(mappings.CANONICAL)
    monkeypatch.setattr(mappings, "CANONICAL", deepcopy(original))
    additions = [
        {
            "name": "fixture gelatin",
            "unit": "g",
            "tags": [],
            "animal_constituents": ["gelatin"],
            "source_evidence": ["source span"],
        }
    ]
    path = tmp_path / "asian_ingredients.json"
    path.write_text(json.dumps(additions), encoding="utf-8")
    assert mappings._append_reviewed_ingredients(path, catalog="Asian") == additions
    assert mappings.CANONICAL["fixture gelatin"] == additions[0]
    assert all(mappings.CANONICAL[name] == value for name, value in original.items())


@pytest.mark.parametrize("names", [["rice"], ["fixture identity", "fixture identity"]])
def test_additional_identity_manifest_rejects_replacement_or_duplicate_before_mutation(
    tmp_path, monkeypatch, names
):
    original = deepcopy(mappings.CANONICAL)
    monkeypatch.setattr(mappings, "CANONICAL", deepcopy(original))
    path = tmp_path / "asian_ingredients.json"
    path.write_text(json.dumps([{"name": name, "unit": "g", "tags": []} for name in names]))
    with pytest.raises(ValueError, match="canonical ingredient"):
        mappings._append_reviewed_ingredients(path, catalog="Asian")
    assert mappings.CANONICAL == original


def test_absent_asian_manifest_is_optional_only_for_imports(tmp_path):
    path = tmp_path / "asian_ingredients.json"
    assert mappings._append_reviewed_ingredients(path, catalog="Asian", optional=True) == []
    with pytest.raises(FileNotFoundError):
        mappings._append_reviewed_ingredients(path, catalog="Asian")


def test_asian_quality_manifest_is_loaded_and_source_hash_bound(tmp_path, monkeypatch):
    row = candidate()["data"]
    decision = {
        "source": row["source"],
        "external_id": row["external_id"],
        "content_hash": row["content_hash"],
        "name": row["name"],
        "category": "main",
        "reason": "Complete source-supported preparation.",
    }
    for filename in ("recipe_quality_reviews.json", "expansion_quality_reviews.json"):
        (tmp_path / filename).write_text(json.dumps({"policy": POLICY, "decisions": []}))
    (tmp_path / "asian_quality_reviews.json").write_text(
        json.dumps({"policy": POLICY, "decisions": [decision]})
    )
    monkeypatch.setattr(recipe_quality, "Path", lambda _: tmp_path / "recipe_quality.py")
    recipe_quality.reviewed_catalog.cache_clear()
    try:
        assert recipe_quality.review_for(row) == {"policy": POLICY, **decision}
        with pytest.raises(ValueError, match="differs from pinned"):
            recipe_quality.review_for({**row, "content_hash": "0" * 64})
    finally:
        recipe_quality.reviewed_catalog.cache_clear()


def test_asian_bundle_is_explicit_and_requires_both_metadata_manifests(tmp_path, monkeypatch):
    bundle = {"policy": "fixture-only", "recipes": [candidate()]}
    (tmp_path / "asian_catalog.json.gz").write_bytes(gzip.compress(json.dumps(bundle).encode()))
    monkeypatch.setattr(activation, "Path", lambda _: tmp_path / "promote_discovery_catalog.py")
    with pytest.raises(ValueError, match="Asian activation requires"):
        activation.load_bundle("asian")
    (tmp_path / "asian_ingredients.json").write_text("[]")
    (tmp_path / "asian_quality_reviews.json").write_text(
        json.dumps({"policy": POLICY, "decisions": []})
    )
    for filename in ("recipe_quality_reviews.json", "expansion_quality_reviews.json"):
        (tmp_path / filename).write_text(json.dumps({"policy": POLICY, "decisions": []}))
    monkeypatch.setattr(recipe_quality, "Path", lambda _: tmp_path / "recipe_quality.py")
    recipe_quality.reviewed_catalog.cache_clear()
    try:
        with pytest.raises(ValueError, match="pinned quality review for every recipe"):
            activation.load_bundle("asian")
        data = bundle["recipes"][0]["data"]
        decision = {key: data[key] for key in ("source", "external_id", "content_hash", "name")} | {
            "category": "main",
            "reason": "Complete source-supported preparation.",
        }
        (tmp_path / "asian_quality_reviews.json").write_text(
            json.dumps({"policy": POLICY, "decisions": [decision]})
        )
        recipe_quality.reviewed_catalog.cache_clear()
        assert activation.load_bundle("asian") == bundle
    finally:
        recipe_quality.reviewed_catalog.cache_clear()


def test_asian_promotion_preserves_cuisine_source_unknown_amount_and_is_append_only(db):
    row = candidate()
    original = deepcopy(row["data"])
    bundle = {"policy": "fixture-only", "recipes": [row]}
    assert activation.promote_discovery_catalog(db, bundle=bundle)["recipes_added"] == 1
    assert db.scalar(select(Recipe.id)) is None
    first = activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)
    db.flush()
    recipe = db.scalar(select(Recipe))
    assert recipe.cuisine == "Japanese"
    assert recipe.instructions.startswith(original["instructions"])
    assert original["license"]["attribution"] in recipe.instructions
    assert original["license"]["url"] in recipe.instructions
    assert recipe.ingredients[0].quantity is None
    assert recipe.ingredients[0].source_measure == "適量 / as needed"
    imported = db.scalar(select(ImportedRecipe))
    assert all(imported.data[key] == value for key, value in original.items())
    assert first["prices_added"] == 0 and db.scalar(select(IngredientPrice.id)) is None
    assert (
        activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)["recipes_added"] == 0
    )


@pytest.mark.parametrize("cuisine", ["", "   ", "x" * 81, ["Japanese"]])
def test_invalid_cuisine_is_rejected_before_shared_target_mutation(db, cuisine):
    bundle = {"policy": "fixture-only", "recipes": [candidate(cuisine=cuisine)]}
    with pytest.raises(ValueError, match="cuisine"):
        activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)
    assert not db.new and not db.dirty


@pytest.mark.parametrize(
    "animal, diet",
    [("lamb", "vegetarian"), ("gelatin", "vegan"), ("honey", "vegan"), ("milk", "vegan")],
)
def test_declared_animal_constituents_cannot_receive_contradictory_diet_tags(
    db, monkeypatch, animal, diet
):
    identity = "fixture animal constituent"
    monkeypatch.setitem(
        mappings.CANONICAL,
        identity,
        {"name": identity, "unit": "g", "tags": [], "animal_constituents": [animal]},
    )
    bundle = {"policy": "fixture-only", "recipes": [candidate(canonical=identity, tags=[diet])]}
    with pytest.raises(ValueError, match="Diet review contradicts ingredients"):
        activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)
    assert not db.new and not db.dirty


def test_declared_honey_is_compatible_with_explicit_vegetarian_review(db, monkeypatch):
    identity = "fixture honey"
    monkeypatch.setitem(
        mappings.CANONICAL,
        identity,
        {"name": identity, "unit": "g", "tags": [], "animal_constituents": ["honey"]},
    )
    bundle = {
        "policy": "fixture-only",
        "recipes": [candidate(canonical=identity, tags=["vegetarian"])],
    }
    assert activation.promote_discovery_catalog(db, bundle=bundle)["recipes_added"] == 1


def test_existing_lamb_identity_retains_empty_tags_but_source_origin_blocks_vegetarian(db):
    canonical_before = deepcopy(mappings.CANONICAL["lamb"])
    assert canonical_before["tags"] == []
    bundle = {
        "policy": "fixture-only",
        "recipes": [candidate(canonical="lamb", tags=["vegetarian"], animal_constituents=["lamb"])],
    }
    with pytest.raises(ValueError, match="Diet review contradicts ingredients"):
        activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)
    assert mappings.CANONICAL["lamb"] == canonical_before
    assert not db.new and not db.dirty


@pytest.mark.parametrize("declared", ["lamb", [None], [""]])
def test_malformed_source_animal_declaration_cannot_bypass_diet_review(db, declared):
    bundle = {
        "policy": "fixture-only",
        "recipes": [candidate(tags=["vegetarian"], animal_constituents=declared)],
    }
    with pytest.raises(ValueError, match="Invalid reviewed animal constituent"):
        activation.promote_discovery_catalog(db, bundle=bundle, dry_run=False)
    assert not db.new and not db.dirty
