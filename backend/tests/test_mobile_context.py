"""Cross-stage integrity checks for the public Android contextual-scoring experiment."""

import json
from itertools import combinations

import pytest

from research.mobile_context.shortlist_bounds import hit_bounds
from research.mobile_context.trial import load_scores, ordered


def test_shortlist_ceiling_agrees_with_every_possible_five_card_selection():
    for matches in range(7):
        labels = ["U"] * matches + ["X"] * (6 - matches)
        possible = [int("U" in row) for row in combinations(labels, 5)]
        assert hit_bounds(labels, {"C", "U"}, 5) == [min(possible), max(possible)]


def test_tied_classifier_scores_preserve_order_and_tail():
    head = [9, 3, 7, 4]
    rows = {"q:9": {"score": 0.2}, "q:3": {"score": 0.8}, "q:7": {"score": 0.8000001}}
    assert ordered(head, rows, "q", 3) == [3, 7, 9, 4]


def test_device_probabilities_are_checked_against_their_stage(tmp_path):
    output = tmp_path / "result.jsonl"
    ready = {"ready": True, "stage": "verify", "load_ms": 12}
    result = {"id": "q:7", "probs": [0, 1, 0, 0], "score": 2 / 3}

    def emit(*rows):
        output.write_text("\n".join(json.dumps(v) for v in (ready, *rows)), encoding="utf8")

    emit(result)
    assert load_scores(output, "verify") == {"q:7": result}
    with pytest.raises(ValueError):
        load_scores(output, "rank")
    for bad in (float("nan"), 0.1):
        emit({**result, "score": bad})
        with pytest.raises(ValueError):
            load_scores(output, "verify")
    emit(result, result)
    with pytest.raises(ValueError):
        load_scores(output, "verify")
