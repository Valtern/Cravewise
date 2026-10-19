import copy

import pytest

from research.known_item.dataset import choose, validate_pair
from research.known_item.evaluate import evaluate, summarize
from research.known_item.generate import repair_quotes


def pair():
    first = {"claim": "chicken", "quote": "chicken pieces"}
    second = {"claim": "garlic", "quote": "minced garlic"}
    return {
        "recipe_id": 7,
        "vague": {
            "text": "I feel like some chicken with a bit of garlic tonight",
            "conditions": [first, second],
        },
        "complex": {
            "text": (
                "I feel like some chicken with garlic, cooked slowly in a pot with onions "
                "until the meat is tender"
            ),
            "conditions": [
                first,
                second,
                {"claim": "onions", "quote": "sliced onions"},
                {"claim": "tender simmered meat", "quote": "Simmer until tender"},
            ],
        },
    }


def source():
    return {
        "recipe_id": 7,
        "name": "Paprikash Special",
        "evidence": "chicken pieces; minced garlic; sliced onions. Simmer until tender.",
    }


def test_sample_is_input_order_independent_unique_and_recipe_disjoint():
    ids = list(range(200))
    first = choose(ids, size=120, development=24)
    assert first == choose(ids[::-1], size=120, development=24)
    assert len(first) == len(set(first)) == 120
    assert sum(split == "development" for split in first.values()) == 24
    with pytest.raises(ValueError):
        choose([1, 1, 2], size=2, development=1)


def test_generation_retains_quoted_core_and_rejects_inventions_or_title_leaks():
    validate_pair(pair(), source())
    bad = copy.deepcopy(pair())
    bad["complex"]["conditions"][-1]["quote"] = "crispy golden coating"
    with pytest.raises(ValueError, match="quote"):
        validate_pair(bad, source())
    bad = copy.deepcopy(pair())
    bad["vague"]["text"] = "I want some Paprikash Special with garlic for dinner tonight"
    with pytest.raises(ValueError, match="title"):
        validate_pair(bad, source())
    bad = copy.deepcopy(pair())
    bad["complex"]["conditions"][0] = {"claim": "rice", "quote": "sliced onions"}
    with pytest.raises(ValueError, match="core"):
        validate_pair(bad, source())


def example():
    return {
        "results": [
            {
                "id": "q1",
                "recipe_id": 1,
                "split": "final",
                "kind": "vague",
                "category": "other",
                "serving_guard": None,
                "applied": True,
                "baseline": [2, 1, 3, 4, 5, 6],
                "verified_full": [1, 2, 3, 4, 5, 6],
                "head": [2, 1, 3, 4, 5, 6],
                "verifier_head": [1, 2, 3, 4, 5, 6],
            },
            {
                "id": "q2",
                "recipe_id": 1,
                "split": "final",
                "kind": "complex",
                "category": "other",
                "serving_guard": None,
                "applied": True,
                "baseline": [2, 3, 4, 5, 6, 1],
                "verified_full": [2, 3, 4, 5, 1, 6],
                "head": [2, 3, 4, 5, 6, 1],
                "verifier_head": [2, 3, 4, 5, 1, 6],
            },
        ]
    }


def test_single_positive_metrics_use_all_ranks_and_cluster_by_recipe():
    result = evaluate(example(), samples=100)
    assert result["systems"]["baseline"]["recall@1"] == 0
    assert result["systems"]["baseline"]["recall@5"] == 0.5
    assert result["systems"]["baseline"]["mrr"] == pytest.approx((1 / 2 + 1 / 6) / 2)
    assert result["systems"]["verified_full"]["recall@5"] == 1
    assert result["paired"]["recall@5"]["difference"] == 0.5
    assert result["paired"]["recall@5"]["bootstrap_95"] == [0.5, 0.5]
    assert result["recipe_clusters"] == 1
    assert result["per_query"][1]["gpu_failure_stage"] == "recovered"


@pytest.mark.parametrize("failure", ["duplicate", "missing", "foreign", "duplicate-query"])
def test_incomplete_or_mismatched_full_rankings_fail_closed(failure):
    payload = example()
    row = payload["results"][0]
    if failure == "duplicate":
        row["verified_full"][-1] = 1
    elif failure == "missing":
        row["verified_full"].pop()
    elif failure == "foreign":
        row["verified_full"][-1] = 900
    else:
        payload["results"].append(copy.deepcopy(row))
    with pytest.raises(ValueError):
        evaluate(payload, samples=100)


def test_the_selected_split_cannot_silently_mix_development_with_final():
    payload = example()
    payload["results"][0]["split"] = "development"
    with pytest.raises(ValueError, match="split"):
        evaluate(payload, samples=100)


def test_a_recipe_missing_its_paired_description_cannot_change_the_unit():
    payload = example()
    payload["results"].pop()
    with pytest.raises(ValueError, match="paired"):
        evaluate(payload, samples=100)


def test_missing_stage_trace_cannot_masquerade_as_a_coverage_failure():
    payload = example()
    del payload["results"][0]["head"]
    del payload["results"][0]["verifier_head"]
    with pytest.raises(ValueError, match="trace"):
        evaluate(payload, samples=100)


def test_cutoffs_are_inclusive_and_mrr_is_not_truncated_at_ten():
    rows = [{"ranks": {"baseline": rank}} for rank in [1, 5, 10, 11]]
    result = summarize(rows, "baseline")
    assert [result[f"recall@{k}"] for k in [1, 5, 10]] == [0.25, 0.5, 0.75]
    assert result["mrr"] == pytest.approx((1 + 1 / 5 + 1 / 10 + 1 / 11) / 4)
    assert result["rank_counts"]["11-20"] == 1


def test_three_letter_ingredients_are_valid_exact_source_quotes():
    row, recipe = pair(), source()
    recipe["evidence"] += " Use an egg."
    row["complex"]["text"] += ", with egg in the mix"
    row["complex"]["conditions"].append({"claim": "egg in the mix", "quote": "egg"})
    validate_pair(row, recipe)


def test_whitespace_only_quote_repair_preserves_queries_and_logs_original():
    row, recipe = pair(), source()
    recipe["evidence"] = recipe["evidence"].replace("Simmer until tender", "Simmer\n  until tender")
    original = row["complex"]["text"]
    changes = repair_quotes(row, recipe)
    assert row["complex"]["text"] == original
    assert changes[0]["original"] == "Simmer until tender"
    assert row["complex"]["conditions"][-1]["quote"] == "Simmer\n  until tender"
    validate_pair(row, recipe)
    row["complex"]["conditions"][-1]["quote"] = "fry until crispy"
    assert repair_quotes(row, recipe) == []
    with pytest.raises(ValueError, match="quote"):
        validate_pair(row, recipe)


def test_a_generic_main_ingredient_title_is_allowed_like_chicken_or_fish():
    row, recipe = pair(), source()
    recipe["name"] = "Crayfish"
    recipe["evidence"] = recipe["evidence"].replace("chicken", "crayfish")
    for kind in ["vague", "complex"]:
        row[kind]["text"] = row[kind]["text"].replace("chicken", "crayfish")
        row[kind]["conditions"][0] = {"claim": "crayfish", "quote": "crayfish pieces"}
    validate_pair(row, recipe)


def test_frozen_artifact_identity_and_all_metric_objects_reproduce():
    from research.known_item.verify import verify

    verify()
