"""Replay real A100 probabilities through serving policy; no GPU/network in CI."""

import gzip
import json
from pathlib import Path

import pytest

from app.services.craving_pipeline import CravingPipeline
from app.services.craving_verifier import expected_grade

ROOT = Path(__file__).parents[1] / "research/stage_aware"


@pytest.mark.parametrize(
    "input_name,output_name,query_id",
    [
        (input_name, output_name, row["id"])
        for input_name, output_name in [
            ("development-input.json.gz", "development-verified.json.gz"),
            ("development-corrected-input.json.gz", "development-corrected-output.json.gz"),
            ("confirmation-input.json.gz", "confirmation-output.json.gz"),
            (
                "../known_item/development-input.json.gz",
                "../known_item/development-output.json.gz",
            ),
            ("../known_item/final-input.json.gz", "../known_item/final-output.json.gz"),
        ]
        for row in json.loads(gzip.decompress((ROOT / output_name).read_bytes()))["results"]
        if row.get("applied", True)
    ],
)
def test_serving_policy_reproduces_recorded_a100_order_and_reuses_cached_scores(
    input_name, output_name, query_id
):
    payload = json.loads(gzip.decompress((ROOT / input_name).read_bytes()))
    output = json.loads(gzip.decompress((ROOT / output_name).read_bytes()))
    row = next(row for row in output["results"] if row["id"] == query_id)
    evidence = {int(key): value["text"] for key, value in payload["documents"].items()}
    names = {int(key): value["name"] for key, value in payload["documents"].items()}

    class Coarse:
        calls = 0

        def score(self, queries, texts):
            self.calls += 1
            assert queries == [row["text"]]
            assert texts == [evidence[key] for key in row["head"]]
            return [row["condition_scores"][0]]

    class Verifier:
        calls = 0

        def score(self, query, texts):
            self.calls += 1
            assert query == row["text"]
            assert texts == [evidence[key] for key in row["verifier_head"]]
            probs = row["full_class_probs"]
            return [expected_grade(values) for values in probs], probs

    coarse, verifier = Coarse(), Verifier()
    pipeline = CravingPipeline(coarse, verifier)
    actual, priorities = pipeline.rank(row["text"], row["baseline"], evidence, names)
    assert actual == row["verified_full"]
    assert set(actual) == set(row["baseline"]) and len(actual) == len(row["baseline"])
    assert all(priorities[a] >= priorities[b] for a, b in zip(actual, actual[1:], strict=False))
    assert pipeline.rank(row["text"], row["baseline"], evidence, names) == (actual, priorities)
    assert coarse.calls == verifier.calls == 1
