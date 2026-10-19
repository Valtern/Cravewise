import pytest

from research.stage_aware.evaluate import evaluate


def example():
    payload = {
        "results": [
            {
                "id": "q1",
                "group": "g1",
                "text": "crispy food",
                "language": "en",
                "serving_guard": None,
                "kind": "sensory",
                "baseline": [1, 2, 3, 4, 5, 6],
                "candidate": [2, 3, 4, 5, 6, 1],
            }
        ]
    }
    labels = {
        "judgments": [
            {"query_id": "q1", "recipe_id": i, "grade": grade}
            for i, grade in enumerate([0, 1, 2, 3, 0, 3], 1)
        ]
    }
    return payload, labels


def test_evaluation_counts_useful_partials_separately_and_pairs_intents():
    payload, labels = example()
    result = evaluate(payload, labels, ["baseline", "candidate"], samples=100)
    assert result["summary"]["baseline"]["useful_p5"] == 0.4
    assert result["summary"]["candidate"]["useful_p5"] == 0.6
    assert result["summary"]["candidate"]["full_p5"] == 0.4
    assert result["paired_differences"]["candidate"]["useful_p5"]["groups_better"] == 1
    assert result["paired_differences"]["candidate"]["useful_p5"]["bootstrap_95"] == pytest.approx(
        [0.2, 0.2]
    )


def test_an_unjudged_new_result_cannot_silently_become_irrelevant():
    payload, labels = example()
    labels["judgments"].pop()
    with pytest.raises(ValueError, match="Unjudged"):
        evaluate(payload, labels, ["baseline", "candidate"], samples=100)
