import gzip
import hashlib
import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.data.promote_phase1_safety import promote_phase1_safety
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import evaluate_recipe, recommend_from_candidates
from research.culinary_cards.catalog_replay import SCENARIOS, seed_public
from research.everyday_sources.safety_replay import replay
from research.phase1.oracle import Oracle
from research.phase1.snapshot import candidates, encoded, load

BACKEND = Path(__file__).resolve().parents[1]
FROZEN = BACKEND / "research/culinary_cards/catalog-expanded.json.gz"
ADDITIONS = set(range(989, 1028))
GENERIC_OIL = {989, 990, 993, 995, 998, 1006, 1008, 1012, 1018, 1022, 1023}
PAST_PEANUT_MISSES = GENERIC_OIL - {998}
PAST_SOY_MISSES = {995, 1008, 1012, 1018, 1022}
REQUIRED_WATER = {991, 992, 994, 997, 998, 1002, 1004, 1010, 1011, 1020}


def evaluate(recipe, **kwargs):
    return evaluate_recipe(recipe, MealSearchConstraints(budget=None, **kwargs))


@pytest.fixture(scope="module")
def frozen():
    snapshot, _ = load(FROZEN)
    return snapshot


@pytest.fixture(scope="module")
def corrected(frozen):
    snapshot, report = replay(frozen)
    snapshot = json.loads(json.dumps(snapshot, default=encoded, ensure_ascii=False))
    return snapshot, report


def test_akarange_projects_current_curation_without_rewriting_licensed_instructions(frozen):
    recipe = next(r for r in candidates(frozen) if r.id == 158)
    archived = recipe.instructions
    assert "dairy, egg, gluten, peanut, soy restrictions." in archived
    result = evaluate(recipe, restrictions=["dairy", "egg", "gluten"])
    assert result.instructions == archived.replace("dairy, egg, gluten, peanut, soy", "peanut, soy")
    assert recipe.instructions == archived
    for allergen in ("peanut", "soy"):
        assert evaluate(recipe, restrictions=[allergen]) is None
    data = recipe.import_record.data
    recipe.import_record.data = {
        **data,
        "curation": {**data["curation"], "uncertain_restrictions": []},
    }
    assert evaluate(recipe).instructions == archived.rsplit("\n", 1)[0].removesuffix("\r")
    assert recipe.instructions == archived


def test_all_additions_honor_oil_holds_through_the_production_filter(frozen, corrected):
    old = [r for r in candidates(frozen) if r.id in ADDITIONS]
    new = [r for r in candidates(corrected[0]) if r.id in ADDITIONS]
    assert len(old) == len(new) == 39
    assert {
        r.id
        for r in new
        if any(i.ingredient.normalized_name == "cooking oil" for i in r.ingredients)
    } == GENERIC_OIL

    def visible(recipes, **kwargs):
        constraints = MealSearchConstraints(budget=None, recipe_scope="all", limit=100, **kwargs)
        return {row.id for row in recommend_from_candidates(recipes, constraints).recommendations}

    assert visible(new) == ADDITIONS
    for allergen, misses in (("peanut", PAST_PEANUT_MISSES), ("soy", PAST_SOY_MISSES)):
        for key in ("restrictions", "excluded_ingredients"):
            before = visible(old, **{key: [allergen]})
            after = visible(new, **{key: [allergen]})
            assert after == before - misses
        assert not visible(new, excluded_ingredients=[f"{allergen} oil"]) & GENERIC_OIL
    for key in ("chicken", "dairy", "egg", "gluten", "seafood", "pork", "beef"):
        assert visible(old, restrictions=[key]) == visible(new, restrictions=[key])
    assert 1021 not in visible(new, restrictions=["peanut"])
    assert 1017 in visible(new, restrictions=["peanut", "soy"])


def test_chosen_variants_are_visible_to_customers_and_follow_the_same_exclusions(corrected):
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        selected = {999, 1013, 1014, 1017, 1018, 1025, 1026}
        snapshot = corrected[0]
        narrow = {
            **snapshot,
            "recipes": [r for r in snapshot["recipes"] if r["recipe"]["id"] in selected],
        }
        with Session(engine) as session, session.begin():
            seed_public(session, narrow)
        with Session(engine) as session:
            recipes = {r.id: r for r in list_recipe_candidates(session, serving=True)}
            kugel = recipes[1018]
            assert "data" not in vars(kugel.import_record)
            kwargs = {"restrictions": ["chicken"], "excluded_ingredients": ["schmaltz"]}
            result = evaluate(kugel, **kwargs)
            oil = next(line for line in result.missing_ingredients if line.name == "cooking oil")
            assert oil.source_measure == "½ cup (120 ml) vegetable oil"
            assert "Heat the vegetable oil" in result.instructions
            assert "withheld for declared peanut, soy restrictions." in result.instructions
            assert "melted schmaltz or vegetable oil" in result.attribution.changes
            covered = evaluate(kugel, available_ingredients=["cooking oil"], **kwargs)
            assert covered.covered_ingredients[0].source_measure == oil.source_measure
            assert evaluate(kugel, excluded_ingredients=["vegetable oil"]) is None

            oats = evaluate(recipes[1014], restrictions=["soy"])
            assert next(
                i for i in oats.missing_ingredients if i.name == "rolled oats"
            ).source_measure == ("½ cup (45 g) rolled oats")
            custard = evaluate(recipes[1025], restrictions=["seafood", "soy"])
            sesame = next(i for i in custard.missing_ingredients if i.name == "sesame oil")
            assert sesame.source_measure == "1 ml sesame oil"
            assert evaluate(recipes[1025], excluded_ingredients=["sesame oil"]) is None
            assert evaluate(recipes[1013], restrictions=["pork"]) is None
            assert evaluate(recipes[1013], excluded_ingredients=["cooking oil"])
            assert evaluate(recipes[1017], excluded_ingredients=["soup mix"])
            assert evaluate(recipes[1026], restrictions=["chicken"])
            assert "Fry the eggs in the dry pan" in evaluate(recipes[999]).instructions
    finally:
        engine.dispose()


def test_required_method_water_is_visible_to_cook_now_without_invented_amounts(corrected):
    recipes = [r for r in candidates(corrected[0]) if r.id in REQUIRED_WATER]
    assert {r.id for r in recipes} == REQUIRED_WATER
    for recipe in recipes:
        pantry = [i.ingredient.normalized_name for i in recipe.ingredients]
        water = next(i for i in recipe.ingredients if i.ingredient.normalized_name == "water")
        assert not water.is_optional and water.source_measure
        assert water.quantity == (1000 if recipe.id == 1010 else None)
        assert evaluate(recipe, cook_now=True, available_ingredients=pantry)
        pantry.remove("water")
        assert evaluate(recipe, cook_now=True, available_ingredients=pantry) is None


def test_replay_preserves_archived_sources_and_prices_and_matches_the_oracle(frozen, corrected):
    snapshot, report = corrected
    assert snapshot["ingredients"] == frozen["ingredients"]
    originals = {row["recipe"]["id"]: row for row in frozen["recipes"]}
    for row in snapshot["recipes"]:
        recipe_id = row["recipe"]["id"]
        old = originals[recipe_id]
        assert row["recipe"] == old["recipe"] and row["tags"] == old["tags"]
        actual = row["import"]["data"]
        import_without_correction = {
            **row["import"],
            "data": {k: v for k, v in actual.items() if k != "phase1_safety"},
        }
        assert import_without_correction == old["import"]
        if recipe_id not in ADDITIONS:
            assert "phase1_safety" not in actual
        previous_lines = {line["ingredient_id"]: line for line in old["lines"]}
        added = [line for line in row["lines"] if line["ingredient_id"] not in previous_lines]
        assert len(added) == int(recipe_id in REQUIRED_WATER)
        assert [line for line in row["lines"] if line not in added] == old["lines"]

    raw_sources = json.loads(
        gzip.decompress(
            (BACKEND / "research/everyday_sources/source-evidence.json.gz").read_bytes()
        )
    )
    source_rows = {
        (row["import"]["source"], row["import"]["external_id"]): row["import"]["data"]
        for row in snapshot["recipes"]
        if row["recipe"]["id"] in ADDITIONS
    }
    assert len(raw_sources) == 19
    for source in raw_sources:
        archived = source_rows[source["source"], source["external_id"]]
        assert hashlib.sha256(source["text"].encode()).hexdigest() == source["sha256"]
        assert archived["original_source"]["sha256"] == source["sha256"]
        assert archived["revision_url"] == source["revision_url"]

    oracle = Oracle(snapshot)
    for key, settings in SCENARIOS.items():
        rows, _ = oracle.run({"budget": None, **settings})
        assert sorted(row["id"] for row in rows) == report["scenarios"][key]["ids"]
    for allergen in ("peanut", "soy"):
        rows, _ = oracle.run({"budget": None, "recipe_scope": "all", "restrictions": [allergen]})
        assert not {row["id"] for row in rows} & GENERIC_OIL


def test_promotion_rejects_a_drifted_source_before_writing(frozen):
    engine = create_engine("sqlite://")
    try:
        Base.metadata.create_all(engine)
        narrow = {
            **frozen,
            "recipes": [r for r in frozen["recipes"] if r["recipe"]["id"] in ADDITIONS],
        }
        with Session(engine) as session, session.begin():
            rows = seed_public(session, narrow)
            drifted = next(r for r in rows if r.id == 1025)
            drifted.import_record.content_hash = "f" * 64
            with pytest.raises(ValueError, match="safety source changed"):
                promote_phase1_safety(session, dry_run=False)
            assert all("phase1_safety" not in r.import_record.data for r in rows)
    finally:
        engine.dispose()
