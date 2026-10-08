from datetime import UTC, datetime

from app.data.recipe_capabilities import audit

NOW = datetime(2026, 10, 8, tzinfo=UTC)


def fixture(**overrides):
    return {
        "idMeal": "1",
        "strMeal": "Fixture soup",
        "strInstructions": "Cook the ingredients.",
        "strIngredient1": "Salt",
        "strMeasure1": "to taste",
        **overrides,
    }


def test_source_only_measure_supports_pantry_candidate_without_fabricating_quantity():
    report = audit(
        [("https://www.themealdb.com/api/json/v1/1/search.php?f=s", {"meals": [fixture()]})], NOW
    )
    assert report["counts"]["pantry_candidate"] == 1
    assert report["counts"]["budget_quantity_candidate"] == 0
    assert report["recipes"][0]["source_only_lines"] == 1
    assert report["catalog_mutations"] == 0
    assert report["recipes"][0]["capabilities"]["promotion_requires_review"]


def test_mapping_uses_operational_vocabulary_and_never_guesses_unknown_identity():
    payload = {
        "meals": [
            fixture(strIngredient1="Eggs", strMeasure1="2"),
            fixture(idMeal="2", strIngredient1="Unknown mixture"),
        ]
    }
    report = audit([("fixture", payload)], NOW, canonical_names={"egg"})
    assert report["mapped_labels"] == {"Eggs": "egg"}
    assert report["counts"]["alias_labels"] == 1
    assert report["counts"]["unresolved_labels"] == 1
    assert report["counts"]["pantry_candidate"] == 1
    assert report["counts"]["budget_quantity_candidate"] == 1
    assert report == audit([("fixture", payload)], NOW, canonical_names={"egg"})
    restricted = audit([("fixture", payload)], NOW, canonical_names={"rice"})
    assert restricted["counts"]["pantry_candidate"] == 0


def test_bad_instructions_or_malformed_slots_are_not_promotable_candidates():
    payload = {
        "meals": [
            fixture(strInstructions=""),
            fixture(idMeal="2", strIngredient2=None, strMeasure2="1 cup"),
        ]
    }
    report = audit([("fixture", payload)], NOW)
    assert report["counts"]["pantry_candidate"] == 0


def test_reviewed_plural_aliases_preserve_identity_without_new_ontology():
    payload = {
        "meals": [
            fixture(strIngredient1="Walnuts"),
            fixture(idMeal="2", strIngredient1="Breadcrumbs"),
            fixture(idMeal="3", strIngredient1="Flour"),
        ]
    }
    report = audit([("fixture", payload)], NOW)
    assert report["mapped_labels"] == {"Breadcrumbs": "bread crumbs", "Walnuts": "walnut"}
    assert report["unresolved_labels"] == ["Flour"]
    assert report["counts"]["pantry_candidate"] == 2
