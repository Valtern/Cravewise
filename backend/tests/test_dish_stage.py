"""Research integrity tests, independent of sparse AI relevance judgments."""

import pytest

from research.dish_stage.rank import (
    abstains,
    condition_rank,
    field_orders,
    field_rank,
    head,
    validate_plan,
)


def test_no_lexical_evidence_preserves_dense_discovery():
    order = [3, 1, 2]
    docs = {1: "rice", 2: "noodles", 3: "chicken"}
    channels = field_orders("cozy crunchy", order, docs, docs)
    assert channels == [[], []]
    assert field_rank(order, channels) == order


def test_channels_never_introduce_ineligible_recipe():
    titles = {1: "pizza", 2: "beans", 3: "pizza"}
    channels = field_orders("pizza", [2, 1], titles, titles)
    assert channels == [[1], [1]]
    assert field_rank([2, 1], channels) == [1, 2]
    assert head([2, 1], channels[0]) == [2, 1]


def test_large_one_condition_gain_cannot_compensate_for_worst_rank():
    assert condition_rank([1, 2, 3, 4], [1, 2, 3], [[100, 0], [2, 2], [0, 100]]) == [2, 1, 3, 4]


def test_equal_similarity_retains_original_order_including_rescued_head():
    assert condition_rank([1, 2, 3, 4], [1, 3, 2], [[1, 1]] * 3) == [1, 2, 3, 4]
    with pytest.raises(ValueError):
        condition_rank([1, 2], [1, 5], [[1], [2]])
    with pytest.raises(ValueError):
        condition_rank([1], [1], [[float("nan")]])


def test_guard_ambiguity_and_no_identity_abstain_without_inventing_food():
    plan = {"identity": "", "essential": ["crunchy"], "negotiable": [], "ambiguous": False}
    validate_plan("Something crunchy", plan)
    assert abstains(plan, None)
    assert abstains({**plan, "identity": "crunchy", "ambiguous": True}, None)
    assert abstains({**plan, "identity": "crunchy"}, "restriction_guidance")
    with pytest.raises(ValueError):
        validate_plan("Something crunchy", {**plan, "identity": "chicken"})


def test_frozen_artifacts_reproduce_without_inference():
    from research.dish_stage.verify import verify

    verify()
