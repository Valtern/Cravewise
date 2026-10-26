import pytest

from research.human_feedback.fusion import fuse, sparse_order
from research.human_feedback.presentation import present_line


def test_fusion_is_stable_and_never_adds_excluded_candidates():
    order = [3, 1, 2, 4]
    result = fuse(order, [[2, 4], [1, 3]])
    assert set(result) == set(order) and len(result) == len(order)
    assert result == fuse(order, [[2, 4], [1, 3]])
    assert fuse(order, [[]]) == order
    assert fuse([], [[]]) == []
    with pytest.raises(ValueError):
        fuse(order, [[99]])
    with pytest.raises(ValueError):
        fuse([1, 1], [[]])


def test_zero_overlap_is_not_an_arbitrary_sparse_vote_and_ties_keep_dense_order():
    assert sparse_order("noodles", [2, 1], {1: "rice", 2: "potatoes"}) == []
    assert sparse_order("noodles", [2, 1], {1: "noodles", 2: "noodles"}) == [2, 1]


def test_identity_first_preview_keeps_original_source_and_unknown_amounts():
    line = {"name": "egg", "quantity": "2", "unit": "piece", "source_measure": "鸡蛋 2 个"}
    result = present_line(line)
    assert result["canonical_name"] == "egg"
    assert result["display_name"] == "Egg"
    assert result["catalog_amount"] == "2 piece"
    assert result["original_measure"] == line["source_measure"]
    assert line["quantity"] == "2"
    for value in (None, "NaN", "Infinity", "-1", "unavailable"):
        result = present_line({**line, "quantity": value})
        assert result["catalog_amount"] is None
        assert result["amount_notice"] == "See original measure"
        assert result["original_measure"] == "鸡蛋 2 个"


def test_preview_never_invents_a_conversion_or_merges_distinct_names():
    line = {"name": "somen noodles", "quantity": None, "unit": "g", "source_measure": "2束"}
    assert present_line(line)["catalog_amount"] is None
    assert present_line(line)["canonical_name"] == "somen noodles"
    assert present_line({**line, "name": "rice noodles"})["canonical_name"] == "rice noodles"
    assert present_line({**line, "quantity": "2", "unit": "束"})["catalog_amount"] is None


@pytest.mark.parametrize(
    "constraints",
    [
        {"budget": 0, "cook_now": True, "available_ingredients": []},
        {"budget": None, "restrictions": ["vegan"], "excluded_ingredients": ["garlic"]},
        {"budget": "50", "recipe_scope": "all"},
        {"budget": None, "recipe_scope": "breakfast"},
    ],
)
def test_offline_fusion_cannot_restore_real_phase1_excluded_recipes(constraints):
    from research.human_study.engine import prepare_search

    response = prepare_search({**constraints, "craving": "food"})
    order = response["baseline_order"]
    sparse = sparse_order("grilled chicken", order, {rid: "grilled chicken" for rid in order})
    assert set(fuse(order, [sparse])) == set(order)
    assert len(fuse(order, [sparse])) == len(order)
    if constraints.get("cook_now"):
        assert order == []


def test_frozen_public_development_metrics_reproduce_without_models_or_private_data(tmp_path):
    from research.human_feedback.benchmark import HERE, evaluate
    from research.semantic_upgrade.metrics import read

    expected = read(HERE / "polish-metrics.json")
    result = evaluate(output=tmp_path / "reproduced.json")

    def compare(actual, frozen):
        # Python 3.12 changed float summation. Keep counts, ranks, labels and
        # structure exact; allow only numerical rounding in calculated metrics.
        if isinstance(frozen, dict):
            assert actual.keys() == frozen.keys()
            for key in frozen:
                compare(actual[key], frozen[key])
        elif isinstance(frozen, list):
            assert len(actual) == len(frozen)
            for value, reference in zip(actual, frozen, strict=True):
                compare(value, reference)
        elif isinstance(frozen, float):
            assert actual == pytest.approx(frozen, rel=0, abs=1e-12)
        else:
            assert type(actual) is type(frozen)
            assert actual == frozen

    compare(result, expected)


def test_preparation_refuses_to_replace_frozen_artifacts():
    from research.human_feedback.benchmark import HERE, prepare

    with pytest.raises(ValueError, match="empty output directory"):
        prepare(HERE)
