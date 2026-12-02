import pytest

from research.culinary_cards.run_ablation import grade_bounds, target_summary, validate_order


def test_target_proxy_counts_only_eligible_target_and_ranking_hits():
    rows = [
        {"target_id": 2, "eligible": [1, 2], "rankings": {"arm0": [1, 2]}},
        {"target_id": 3, "eligible": [1], "rankings": {"arm0": [1]}},
    ]
    assert target_summary(rows, "arm0") == {
        "requests": 2,
        "target_eligible": 1,
        "target_at_1": 0,
        "target_at_5": 1,
    }


def test_ranking_must_be_permutation_of_eligible():
    validate_order([1, 2], [2, 1])
    with pytest.raises(ValueError, match="membership"):
        validate_order([1, 2], [1, 3])


def test_grade_bounds_preserve_unjudged_and_unknown_as_uncertainty():
    assert grade_bounds(["M", None, "X"], {"C"}) == [0, 1]
    assert grade_bounds(["M", "C", None], {"C"}) == [1, 1]
    assert grade_bounds([], {"C", "U"}) == [0, 0]
