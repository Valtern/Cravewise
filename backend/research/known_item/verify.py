"""Verify benchmark bytes, full-list metrics and optionally all production MiniLM orders."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research.known_item.dataset import BACKEND, choose, frozen_catalog, prepare, validate_pair
from research.known_item.evaluate import evaluate
from research.semantic_upgrade.metrics import read
from research.stage_aware.verify_artifacts import matches

ROOT = Path(__file__).parent

# Two files have evolved since the final experiment. Its original byte pins
# still apply to these archived sources. production_orders checks the current behavior.
ARCHIVED_SOURCE = {
    "app/services/recommendations.py": "original-recommendations.py.gz",
    "research/known_item/verify.py": "original-verifier.py.gz",
}


def production_orders(input_path):
    """Capture complete rankings inside the actual API path, before pagination."""
    from app.schemas.constraints import MealSearchConstraints
    from app.services import recommendations, semantic

    payload = read(input_path)
    _, _, by_id, phase1_order = frozen_catalog()
    encoder = semantic.Encoder(BACKEND / ".semantic-model")
    original = recommendations.rank_feasible
    captured = []

    def record(feasible, documents, query, **kwargs):
        assert [r.id for r in feasible] == phase1_order, "Different authoritative Phase 1 order"
        ranked, status = original(feasible, documents, query, **kwargs)
        assert status in {"semantic", "weak_match"}, "Baseline inference fell back"
        captured.append([r.id for r in ranked])
        return ranked, status

    for query in payload["queries"]:
        with (
            patch.object(semantic, "query_vector", return_value=encoder.encode([query["text"]])[0]),
            patch.object(semantic, "verifier_enabled", return_value=False),
            patch.object(recommendations, "verifier_enabled", return_value=False),
            patch.object(recommendations, "rank_feasible", side_effect=record),
        ):
            response = recommendations.recommend_from_candidates(
                list(by_id.values()),
                MealSearchConstraints(
                    budget=None, recipe_scope="all", craving=query["text"], limit=5
                ),
            )
        if captured[-1] != query["baseline"] or response.total_feasible != len(phase1_order):
            raise ValueError("Real API baseline differs from frozen benchmark")
        if [r.id for r in response.recommendations] != query["baseline"][:5]:
            raise ValueError("API pagination differs from frozen benchmark")
    return len(captured)


def verify(*, baseline=False):
    manifest = read(ROOT / "artifact-manifest.json")
    for name, record in manifest["files"].items():
        path = (ROOT / name).resolve()
        if path.parent != ROOT.resolve():
            raise ValueError("Artifact escaped package")
        if name == "verify.py":
            raw = gzip.decompress(
                (ROOT / ARCHIVED_SOURCE["research/known_item/verify.py"]).read_bytes()
            )
        else:
            raw = (
                path.read_text(encoding="utf-8").encode()
                if record["normalize_lf"]
                else path.read_bytes()
            )
        if hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError(f"Changed artifact: {name}")
    sample = read(ROOT / "sample.json.gz")
    expected = choose(sample["feasible_ids"])
    if {r["recipe_id"]: r["split"] for r in sample["records"]} != expected:
        raise ValueError("Changed recipe sampling")
    sources = {r["recipe_id"]: r for r in sample["records"]}
    seen, orders = set(), 0
    for split in ["development", "final"]:
        input_path = ROOT / f"{split}-input.json.gz"
        payload = read(input_path)
        pairs = read(ROOT / f"{split}-pairs.json.gz")["pairs"]
        for pair in pairs:
            validate_pair(pair, sources[pair["recipe_id"]])
            for kind in ["vague", "complex"]:
                text = pair[kind]["text"].casefold()
                if text in seen:
                    raise ValueError("Query duplicate across splits")
                seen.add(text)
        output = read(ROOT / f"{split}-output.json.gz")
        if (
            output["metadata"]["input_sha256"]
            != hashlib.sha256(input_path.read_bytes()).hexdigest()
        ):
            raise ValueError("Ranking/input mismatch")
        if [q["id"] for q in payload["queries"]] != [q["id"] for q in output["results"]]:
            raise ValueError("Missing or reordered query results")
        for query, result in zip(payload["queries"], output["results"], strict=True):
            if any(result[key] != value for key, value in query.items()):
                raise ValueError("Ranking changed query metadata")
        if not matches(evaluate(output, split=split), read(ROOT / f"{split}-metrics.json.gz")):
            raise ValueError("Metrics did not reproduce")
        if baseline:
            with TemporaryDirectory() as scratch:
                temporary = Path(scratch) / "input.json.gz"
                prepare(ROOT / "sample.json.gz", ROOT / f"{split}-pairs.json.gz", split, temporary)
                if not matches(read(temporary), payload):
                    raise ValueError("Production baseline/evidence did not reproduce")
                orders += production_orders(input_path)
    freeze = read(ROOT / "final-freeze.json")
    final_output = read(ROOT / "final-output.json.gz")
    without_generic = {
        **final_output,
        "results": [q for q in final_output["results"] if q["recipe_id"] != 938],
    }
    if not matches(
        evaluate(without_generic), read(ROOT / "final-without-generic-title-metrics.json.gz")
    ):
        raise ValueError("Generic-title sensitivity did not reproduce")
    for name, sha in freeze["source_hashes"].items():
        raw = (
            gzip.decompress((ROOT / ARCHIVED_SOURCE[name]).read_bytes())
            if name in ARCHIVED_SOURCE
            else (BACKEND / name).read_text(encoding="utf-8").encode()
        )
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"Changed final frozen source: {name}")
    if (
        hashlib.sha256((ROOT / "final-input.json.gz").read_bytes()).hexdigest()
        != freeze["input_sha256"]
    ):
        raise ValueError("Changed final input")
    print(
        json.dumps(
            {
                "artifact_hashes_verified": len(manifest["files"]),
                "metrics_reproduced": 3,
                "queries": len(seen),
                "production_baseline_orders_reproduced": orders,
                "metric_absolute_tolerance": 1e-12,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    verify(baseline=parser.parse_args().baseline)
