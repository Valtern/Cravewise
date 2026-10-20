"""The study adapter must use real feasibility and fail closed on inference errors."""

from unittest.mock import patch

import pytest

from research.human_study.engine import complete_pair, prepare_search


def test_actual_phase1_is_shared_by_both_arms_and_snapshot_is_recorded():
    with patch(
        "app.services.semantic.score_documents", side_effect=lambda q, docs: [(0.5, 0)] * len(docs)
    ):
        result = prepare_search(
            {"budget": None, "recipe_scope": "all", "craving": "crispy chicken"}
        )
    assert len(result["baseline_order"]) == len(result["recipes"]) == 884
    assert len(set(result["baseline_order"])) == 884
    assert result["metadata"]["catalog_sha256"]
    assert result["metadata"]["source_hashes"]["app/services/craving_pipeline.py"]
    assert result["gpu_input"]["order"] == result["baseline_order"]
    assert result["status"] == "semantic"


def test_existing_query_guard_does_not_become_fake_gpu_inference():
    result = prepare_search({"budget": None, "recipe_scope": "all", "craving": "gluten free"})
    assert result["status"] == "restriction_guidance"
    assert result["gpu_input"] is None
    assert result["metadata"]["gpu_applied"] is False


def test_unavailable_minilm_is_an_error_in_a_comparative_study():
    with patch("app.services.semantic.score_documents", side_effect=RuntimeError("not available")):
        with pytest.raises(RuntimeError, match="MiniLM"):
            prepare_search({"budget": None, "craving": "crispy chicken"})


def test_hard_restrictions_exclusions_budget_and_strict_pantry_are_not_relaxed():
    request = {"budget": 0, "cook_now": True, "available_ingredients": [], "craving": "chicken"}
    result = prepare_search(request)
    assert result["baseline_order"] == []
    assert result["status"] == "no_candidates"
    result = prepare_search(
        {
            "budget": None,
            "recipe_scope": "all",
            "craving": "food",
            "restrictions": ["vegan"],
            "excluded_ingredients": ["garlic"],
        }
    )
    assert result["recipes"]
    for recipe in result["recipes"]:
        assert not set(recipe["tags"]) & {
            "contains-meat",
            "contains-seafood",
            "contains-dairy",
            "contains-egg",
        }
        assert "garlic" not in [i["name"] for i in recipe["all_ingredients"]]


def test_gpu_must_preserve_every_feasible_id_and_report_live_provenance():
    prepared = {"baseline_order": [3, 5, 9], "gpu_input": {}, "metadata": {}}
    with pytest.raises(ValueError, match="membership"):
        complete_pair(prepared, {"order": [3, 5, 5], "metadata": {"device": "A100"}})
    with pytest.raises(ValueError, match="device"):
        complete_pair(prepared, {"order": [9, 5, 3], "metadata": {}})
    result = complete_pair(
        prepared,
        {
            "order": [9, 5, 3],
            "metadata": {
                "device": "NVIDIA A100",
                "policy": "source-verified-top20-v1",
                "live_inference": True,
            },
        },
    )
    assert result["gpu_order"] == [9, 5, 3]


def test_oversized_or_unknown_constraints_fail_validation():
    with pytest.raises(ValueError):
        prepare_search({"budget": None, "craving": "x" * 301})
    with pytest.raises(ValueError):
        prepare_search({"budget": None, "restriction": "vegan"})
