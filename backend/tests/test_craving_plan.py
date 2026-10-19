"""Query plans retain explicit evidence and cannot change feasibility."""

import pytest

from app.services.craving_plan import (
    condition_queries,
    conjunction_scores,
    expand_candidates,
    validate_plan,
)


def test_plan_preserves_named_identity_and_comparative_source_language():
    query = "I want pineapple pizza but make it less cheesy"
    plan = validate_plan(query, {"identity": "pizza", "clauses": ["pineapple", "less cheesy"]})
    checks = condition_queries(query, plan)
    assert checks == [query, "pizza", "pizza; pineapple", "pizza; less cheesy"]


@pytest.mark.parametrize(
    "plan",
    [
        {"identity": "pizza", "clauses": ["low fat"]},
        {"identity": "lasagna", "clauses": ["pineapple"]},
        {"identity": "", "clauses": ["pineapple"]},
        {"identity": "pizza", "clauses": "pineapple"},
        {"identity": "pizza", "clauses": ["pineapple"] * 7},
    ],
)
def test_ungrounded_or_malformed_plan_falls_back(plan):
    assert validate_plan("pineapple pizza", plan) is None


def test_alternatives_are_not_silently_converted_into_conjunction():
    query = "I want chicken or tofu with rice"
    assert validate_plan(query, {"identity": "chicken", "clauses": ["tofu", "rice"]}) is None


def test_original_query_lexical_rescue_is_bounded_and_preserves_every_eligible_id():
    order = list(range(1, 81))
    docs = {key: "A related food" for key in order}
    docs[75] = "A pizza with pineapple"
    names = {key: "Food" for key in order}
    names[75] = "Pineapple pizza"
    expanded = expand_candidates("pineapple pizza", order, docs, names, dense_limit=10)
    assert 75 in expanded[:30]
    assert set(expanded) == set(order) and len(expanded) == len(order)
    assert expanded[:10] == order[:10]
    assert order == list(range(1, 81))


def test_conjunction_does_not_reward_a_single_match_over_complete_conditions():
    values = conjunction_scores([[0.99, 0.7], [0.01, 0.7], [0.99, 0.7]])
    assert values[1] > values[0]


def test_plan_cannot_strip_a_comparative_or_negation_from_its_quoted_property():
    assert (
        validate_plan("pizza but less cheesy", {"identity": "pizza", "clauses": ["cheesy"]}) is None
    )
    assert validate_plan("soup but not too sour", {"identity": "soup", "clauses": ["sour"]}) is None
