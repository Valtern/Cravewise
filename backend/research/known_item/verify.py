"""Verify benchmark bytes, full-list metrics and optionally all production MiniLM orders."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from research.known_item.dataset import choose, prepare, validate_pair
from research.known_item.evaluate import evaluate
from research.semantic_upgrade.metrics import read
from research.stage_aware.verify_artifacts import matches

ROOT = Path(__file__).parent
BACKEND = ROOT.parents[1]


def verify(*, baseline=False):
    manifest = read(ROOT / "artifact-manifest.json")
    for name, record in manifest["files"].items():
        path = (ROOT / name).resolve()
        if path.parent != ROOT.resolve():
            raise ValueError("Artifact escaped package")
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
                orders += len(payload["queries"])
    freeze = read(ROOT / "final-freeze.json")
    for name, sha in freeze["source_hashes"].items():
        if hashlib.sha256((BACKEND / name).read_text(encoding="utf-8").encode()).hexdigest() != sha:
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
                "metrics_reproduced": 2,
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
