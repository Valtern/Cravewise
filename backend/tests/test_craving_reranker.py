"""Reranking preserves feasibility and query scope; normal CI needs no model."""

import math

import pytest

from app.services.craving_reranker import grouped_queries, recipe_evidence, rerank_order


@pytest.mark.parametrize(
    "query",
    [
        "I want pineapple pizza but make it less cheesy",
        "crispy chicken with creamy sauce",
        "spicy tomato soup but not too sour",
        "sweet and sour pork",
        "chicken or tofu with rice",
    ],
)
def test_short_or_logically_ambiguous_queries_retain_the_whole_request(query):
    assert grouped_queries(query) == [query]


def test_grouping_retains_original_identity_and_verbatim_comparative_scope():
    query = "Find pizza; add pineapple; keep the crust crisp; make it less cheesy"
    groups = grouped_queries(query)
    assert groups[0] == query
    assert len(groups) == 3
    assert any("make it less cheesy" in group for group in groups[1:])
    assert all("pizza" in group for group in groups)


def test_reranker_changes_only_the_bounded_head_and_keeps_stable_ties():
    order = [5, 3, 2, 4, 1]
    documents = {key: f"Recipe {key}" for key in order}
    result, scores = rerank_order(
        "crispy chicken",
        order,
        documents,
        lambda queries, texts: [[0.2, 0.9, 0.9]],
        limit=3,
    )
    assert result == [3, 2, 5, 4, 1]
    assert set(result) == set(order)
    assert scores == {5: 0.2, 3: 0.9, 2: 0.9}
    assert order == [5, 3, 2, 4, 1]


@pytest.mark.parametrize("invalid", [[[math.nan, 0]], [[0]], [[0, 0], [0, 0]], [[2, 0]]])
def test_invalid_model_output_cannot_produce_a_partial_ranking(invalid):
    with pytest.raises(ValueError):
        rerank_order("soup", [1, 2], {1: "a", 2: "b"}, lambda *_: invalid)


def test_no_feasible_candidates_does_not_invoke_a_model():
    def fail(*args):
        pytest.fail("model invoked")

    assert rerank_order("soup", [], {}, fail) == ([], {})


def test_no_scorer_sees_ineligible_documents():
    seen = []

    def score(queries, texts):
        seen.extend(texts)
        return [[0.4, 0.6]]

    order, _ = rerank_order("soup", [1, 3], {1: "a", 2: "ineligible", 3: "c"}, score)
    assert seen == ["a", "c"] and order == [3, 1]


def test_evidence_preserves_source_measure_and_servings_without_inferred_properties():
    from test_recommendations import meal, requirement

    line = requirement("cheese", quantity="25")
    line.source_measure = "25 g reduced-fat mozzarella"
    recipe = meal([line], name="Pineapple pizza")
    recipe.instructions = "Bake the pizza.\n\nSource: ignored attribution"
    text = recipe_evidence(recipe)
    assert "25 g reduced-fat mozzarella" in text and "Servings: 2" in text
    assert "Bake the pizza." in text and "ignored attribution" not in text
    assert "less cheesy" not in text


def test_evidence_keeps_ingredient_identity_when_import_measure_contains_only_quantity():
    from test_recommendations import meal, requirement

    line = requirement("somen noodles", quantity="4")
    line.source_measure = "4束"
    text = recipe_evidence(meal([line], name="Noodles"))
    assert "somen noodles" in text and "4束" in text
