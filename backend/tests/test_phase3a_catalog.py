import pytest
from pydantic import ValidationError

from research.phase3a.catalog import DEFAULT, Catalog


@pytest.fixture(scope="module")
def catalog():
    replay = Catalog()
    assert len(replay.recipes) == 942
    replay.recipes = [recipe for recipe in replay.recipes if recipe.id in {103, 269}]
    return replay


# The CI runner has no local ranking weights. Eligibility and quoted evidence
# use the same evaluator with an empty craving. The handset run covers ranking.
REQUEST = {**DEFAULT, "craving": ""}


def test_ingredient_citations_keep_punctuation_inside_a_source_measure():
    catalog = Catalog()
    catalog.recipes = [recipe for recipe in catalog.recipes if recipe.id == 240]
    evidence = catalog.search(REQUEST)["recipes"][0]["evidence"]
    lines = [v for k, v in evidence.items() if k.startswith("I") and k[1:].isdigit()]
    assert len(lines) == 7
    assert "butter (1 tablespoon butter; 1–2 tablespoons butter, for frying)" in lines
    assert "buttermilk (1 cup buttermilk)" in lines


def test_only_retrieved_eligible_recipe_and_bound_evidence(catalog):
    response = catalog.search(REQUEST)
    meal = next(row for row in response["recipes"] if row["id"] == 103)
    facts = meal["evidence"]
    assert "NT$51" in facts["B"] and "category_estimate" in facts["B"]
    assert "Still needed: butter." in facts["P"] and "vegetarian" in facts["D"]
    assert meal["attribution"]["revision_id"] == "4502892"
    assert all(text in meal["instructions"] for key, text in facts.items() if key.startswith("S"))
    assert any("20 minutes" in text and "30 minutes" in text for text in facts.values())
    assert 103 not in {r["id"] for r in catalog.search({**REQUEST, "budget": 20})["recipes"]}
    assert 103 not in {
        r["id"] for r in catalog.search({**REQUEST, "restrictions": ["vegan"]})["recipes"]
    }


def test_pantry_change_unknown_cost_and_invalid_inputs(catalog):
    changed = {**REQUEST, "budget": None, "available_ingredients": ["potato", "butter"]}
    response = catalog.search(changed)
    rows = {r["id"]: r for r in response["recipes"]}
    first, second = rows[103], rows[269]
    assert first["id"] == 103 and "NT$0." in first["evidence"]["B"]
    assert "Still needed: none." in first["evidence"]["P"]
    assert second["id"] == 269 and "cost is unknown" in second["evidence"]["B"]
    assert catalog.search({**REQUEST, "budget": 0})["total"] == 0
    assert catalog.search({**REQUEST, "cook_now": True})["total"] == 0
    cook_now = catalog.search({**changed, "cook_now": True, "budget": 0})
    assert cook_now["total"] == 1 and "Cook Now" in cook_now["recipes"][0]["evidence"]["P"]
    assert (
        catalog.search({**changed, "excluded_ingredients": ["butter"], "cook_now": True})["total"]
        == 0
    )
    with pytest.raises(ValidationError):
        catalog.search({**REQUEST, "restrictions": ["made-up"]})
