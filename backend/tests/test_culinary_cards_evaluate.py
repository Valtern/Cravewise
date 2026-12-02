import pytest

from research.culinary_cards.evaluate import evaluate, make_packet


def example():
    return {
        "evidence_class": "synthetic test fixture",
        "results": [
            {
                "id": "q1",
                "cluster": "person1",
                "text": "warm meal",
                "constraints": {},
                "slices": ["en", "constrained"],
                "answerability": "answerable",
                "eligible": [1, 2, 3],
                "rankings": {
                    "arm0": [1, 2, 3],
                    "arm1": [2, 1, 3],
                    "arm2": [2, 1, 3],
                    "arm3": [2, 3, 1],
                },
            },
            {
                "id": "q2",
                "cluster": "person2",
                "text": "cold meal",
                "constraints": {},
                "slices": ["cjk"],
                "answerability": "unknown",
                "eligible": [1, 2],
                "rankings": {"arm0": [1, 2], "arm1": [1, 2], "arm2": [2, 1], "arm3": [1, 2]},
            },
        ],
    }


def labels():
    return {
        "evidence_class": "synthetic test fixture",
        "judgments": [
            {"query_id": "q1", "recipe_id": 1, "grade": 0},
            {"query_id": "q1", "recipe_id": 2, "grade": 2},
            {"query_id": "q1", "recipe_id": 3, "grade": 1},
            {"query_id": "q2", "recipe_id": 1, "grade": 0},
            {"query_id": "q2", "recipe_id": 2, "grade": 1},
        ],
    }


def test_paired_metrics_exclude_unknown_answerability_and_report_slices():
    result = evaluate(example(), labels(), samples=100)
    assert result["answerability"] == {"answerable": 1, "unanswerable": 0, "unknown": 1}
    assert result["primary"]["arm2"]["useful_at_1"] == 1
    assert result["differences"]["arm2"]["useful_at_1"]["bootstrap_95"] == [1, 1]
    criteria = result["numerical_criteria"]
    assert criteria["useful_at_1"]["gain_met"] is True
    assert criteria["useful_at_1"]["paired_ci_above_zero"] is None
    assert criteria["complete_at_5"]["gain_met"] is False
    assert criteria["en_no_net_loss"] and criteria["constrained_no_net_loss"]
    assert criteria["gpu_ceiling_85_percent_met"] and criteria["gpu_ceiling_share"] == 1.0
    assert result["slices"]["constrained"]["arm0"]["useful_at_1"] == 0


def test_missing_labels_and_changed_eligible_set_fail_closed():
    bad = labels()
    bad["judgments"].pop()
    with pytest.raises(ValueError, match="Unjudged"):
        evaluate(example(), bad, samples=10)
    bad_run = example()
    bad_run["results"][0]["rankings"]["arm2"] = [2, 1, 4]
    with pytest.raises(ValueError, match="eligib"):
        evaluate(bad_run, labels(), samples=10)


def test_scope_review_uses_original_grades_without_rewriting_frozen_run():
    run = example()
    run["results"][0]["answerability"] = "unknown"
    reviewed = labels()
    reviewed["answerability_reviews"] = [
        {"query_id": "q1", "answerability": "answerable"},
        {"query_id": "q2", "answerability": "unanswerable"},
    ]
    result = evaluate(run, reviewed, samples=10)
    assert result["answerability"] == {"answerable": 1, "unanswerable": 1, "unknown": 0}
    assert run["results"][0]["answerability"] == "unknown"
    reviewed["answerability_reviews"][0]["answerability"] = "unanswerable"
    with pytest.raises(ValueError, match="fully judged"):
        evaluate(run, reviewed, samples=10)


def test_frozen_answerability_also_requires_eligible_source_judgments():
    grades = labels()
    grades["judgments"][1]["grade"] = 1
    with pytest.raises(ValueError, match="reviewed complete match"):
        evaluate(example(), grades)
    run = example()
    run["results"][0]["answerability"] = "unanswerable"
    with pytest.raises(ValueError, match="fully judged eligible set"):
        evaluate(run, labels())


def test_blinded_packet_hides_ids_systems_and_ranking_order():
    documents = {str(i): {"name": f"Dish {i}", "evidence": f"Source {i}"} for i in range(1, 4)}
    packet, mapping = make_packet(example(), documents, seed=19)
    assert len(packet["queries"][0]["cards"]) == 3
    assert len(mapping) == 5
    assert all(
        set(card) == {"card_id", "name", "evidence"}
        for q in packet["queries"]
        for card in q["cards"]
    )
    assert "arm0" not in str(packet) and "recipe_id" not in str(packet)


def test_controls_change_only_representation_and_preserve_guard():
    import numpy as np

    from research.culinary_cards.evaluate import control_rankings

    class Encoder:
        def encode(self, texts):
            values = {
                "query": [1, 0],
                "raw 1": [1, 0],
                "raw 2": [0, 1],
                "card 1": [0, 1],
                "card 2": [1, 0],
            }
            return np.asarray([values[text] for text in texts], dtype=np.float32)

    raw = {1: [1, 0], 2: [0, 1]}
    cards = {1: "card 1", 2: "card 2"}
    result = control_rankings("query", [1, 2], raw, cards, Encoder())
    assert result == {"arm0": [1, 2], "arm1": [2, 1]}
    assert control_rankings("query", [1, 2], raw, cards, Encoder(), guarded=True) == {
        "arm0": [1, 2],
        "arm1": [1, 2],
    }
    with pytest.raises(ValueError, match="missing"):
        control_rankings("query", [1, 2], raw, {1: "card 1"}, Encoder())


def test_freeze_detects_changed_inputs():
    from research.culinary_cards.evaluate import freeze, verify_freeze

    frozen = freeze(b'{"run":1}', b'{"source":1}', b"protocol")
    verify_freeze(frozen, b'{"run":1}', b'{"source":1}', b"protocol")
    with pytest.raises(ValueError, match="changed"):
        verify_freeze(frozen, b'{"run":2}', b'{"source":1}', b"protocol")


def test_cached_ceiling_rejects_changed_query_or_evidence():
    import hashlib
    import json

    from research.culinary_cards.evaluate import cached_ceiling

    query = {"id": "q", "text": "warm", "baseline": [1], "serving_guard": None}
    old_input = {"queries": [query], "documents": {"1": {"name": "Dish", "text": "source"}}}
    raw = json.dumps(old_input).encode()
    old_output = {
        "metadata": {
            "input_sha256": hashlib.sha256(raw).hexdigest(),
            "selection_sha256": "policy",
            "source_hashes": {"policy.py": "hash"},
        },
        "results": [{**query, "applied": True, "verified_full": [1]}],
    }
    docs = {"1": {"name": "Dish", "text": "source"}}
    kwargs = {"selection_hash": "policy", "source_hashes": {"policy.py": "hash"}}
    assert cached_ceiling(query, docs, raw, old_output, **kwargs) == [1]
    with pytest.raises(ValueError, match="match"):
        cached_ceiling({**query, "text": "cold"}, docs, raw, old_output, **kwargs)
    with pytest.raises(ValueError, match="match"):
        cached_ceiling(query, {"1": {"name": "Dish", "text": "changed"}}, raw, old_output, **kwargs)
