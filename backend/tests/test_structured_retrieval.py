"""Adversarial role/argument fixtures, independent of development craving IDs."""

import json
from types import SimpleNamespace

import pytest

from research.structured_retrieval import examples
from research.structured_retrieval.culinary import decompose, extract, facet_score, flat_facts


def recipe(method, *, title="Fish dinner", names=("fish", "garlic", "water")):
    return SimpleNamespace(
        name=title,
        instructions=method,
        prep_minutes=None,
        import_record=None,
        ingredients=[
            SimpleNamespace(is_optional=False, ingredient=SimpleNamespace(normalized_name=n))
            for n in names
        ],
    )


def states(query, item, *, relational=True):
    return facet_score(
        decompose(query), extract(item) if relational else flat_facts(item), relational=relational
    )[1]


@pytest.mark.parametrize(
    "method",
    [
        "Wash the fish in cold water. Bake the fish.",
        "Store leftovers cold. Bake the fish.",
        "Keep fish at a safe cold storage temperature.",
        "Serve the fish. Critical Control Point: Hold cold at 40 F.",
    ],
)
def test_cold_preparation_or_storage_is_not_cold_serving(method):
    assert states("cold fish", recipe(method)) == [0, 1]


def test_explicit_serving_temperature_supports_or_contradicts():
    assert states("cold fish", recipe("Bake fish. Serve cold.")) == [1, 1]
    assert states("cold fish", recipe("Bake fish. Serve hot.")) == [-1, 1]


def test_technique_binds_to_its_patient_not_another_ingredient():
    actual = recipe("Fry the garlic and steam the fish.")
    assert states("fried fish", actual) == [0, 1]
    assert states("steamed fish", actual) == [1, 1]
    assert states("fried fish", actual, relational=False) == [1, 1]


def test_serving_temperature_keeps_a_cold_sauce_separate_from_hot_main_food():
    item = recipe("Serve fish hot with cold sauce.")
    assert states("cold fish", item) == [-1, 1]
    assert states("hot fish", item) == [1, 1]


def test_simple_implicit_patient_is_carried_across_actions():
    assert states("steamed fish", recipe("Put the fish in a steamer. Steam for 10 minutes.")) == [
        1,
        1,
    ]


def test_cooking_does_not_invent_crispy_texture():
    assert states("crispy fish", recipe("Fry fish for 4 minutes.")) == [0, 1]


def test_texture_can_bind_explicitly_to_the_main_ingredient():
    assert states("tender fish", recipe("Steam fish until tender.")) == [1, 1]
    assert states("crispy fish", recipe("Serve fish.", title="Crispy fish")) == [1, 1]


def test_sauce_and_garnish_texture_do_not_become_main_fish_texture():
    assert states("smooth fish", recipe("Blend the sauce until smooth. Serve fish.")) == [0, 1]
    assert states("crispy fish", recipe("Garnish the fish with crispy onions.")) == [0, 1]


def test_smoking_oil_is_not_smoked_food():
    assert states("smoked fish", recipe("Heat the oil until smoking. Fry fish.")) == [0, 1]


def test_ingredient_broth_does_not_establish_main_chicken():
    actual = recipe(
        "Boil water with chicken broth.", title="Soup", names=("chicken broth", "water")
    )
    assert states("chicken", actual) == [0]


def test_unknown_is_distinct_from_explicit_negation():
    assert states("not spicy fish", recipe("Serve fish.")) == [0, 1]
    assert states("not spicy fish", recipe("Serve spicy fish.")) == [-1, 1]


def test_negating_one_temperature_does_not_establish_its_opposite():
    assert states("cold fish", recipe("Serve fish not hot.")) == [0, 1]


def test_query_facets_come_from_query_and_moderation_is_not_absolute_negation():
    query = "I would like steamed fish that is not too salty"
    facets = decompose(query)
    assert all(f.evidence in query for f in facets)
    assert {f.dimension for f in facets} == {"method", "ingredient"}
    assert decompose("魚料理") == []


def test_two_attributes_must_both_be_supported_for_a_full_facet_match():
    query = "crispy fried fish"
    score, result = facet_score(decompose(query), extract(recipe("Fry fish until crispy.")))
    assert score == 1 and result == [1, 1, 1]
    _, partial = facet_score(decompose(query), extract(recipe("Fry fish.")))
    assert partial == [0, 1, 1]


def test_alternatives_abstain_and_explicit_minutes_keep_unknown_distinct():
    assert decompose("chicken or beef") == []
    item = recipe("Serve fish.")
    assert states("fish under 30 minutes", item) == [1, 0]
    item.prep_minutes = 45
    assert states("fish under 30 minutes", item) == [1, -1]


def test_postselection_examples_refuse_changed_inputs_before_opening_catalog(tmp_path, monkeypatch):
    (tmp_path / "selection.json").write_text(json.dumps({"signature": {"code": "old"}}))
    monkeypatch.setattr(examples, "signature", lambda _: {"code": "new"})
    monkeypatch.setattr(examples, "load", lambda _: pytest.fail("catalog opened"))
    with pytest.raises(ValueError, match="Changed frozen"):
        examples.run(tmp_path, tmp_path)
