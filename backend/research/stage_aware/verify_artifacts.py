"""Check artifacts and reproduce metrics without model/provider calls."""

import hashlib
import json
import math
from pathlib import Path

from research.semantic_upgrade.metrics import read
from research.stage_aware.evaluate import evaluate

ROOT = Path(__file__).parent


def matches(actual, expected):
    """Keep structure/IDs exact; allow only cross-runtime floating-point roundoff."""
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict):
        return actual.keys() == expected.keys() and all(
            matches(value, expected[key]) for key, value in actual.items()
        )
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(
            matches(a, b) for a, b in zip(actual, expected, strict=True)
        )
    if isinstance(actual, float):
        return math.isclose(actual, expected, rel_tol=0, abs_tol=1e-12)
    return actual == expected


def verify():
    manifest = read(ROOT / "artifact-manifest.json")
    for name, record in manifest["files"].items():
        path = (ROOT / name).resolve()
        if path.parent != ROOT.resolve():
            raise ValueError("Artifact outside the research package")
        data = (
            path.read_text(encoding="utf-8").encode()
            if record["normalize_lf"]
            else path.read_bytes()
        )
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Changed artifact: {name}")
    development = read(ROOT / "development-comparison.json.gz")
    labels = read(ROOT / "development-judgments.json.gz")
    systems = [
        "baseline",
        "monolithic50",
        "full_union",
        "verified_full",
        "verified_plan",
        "corrected",
    ]
    variants = {
        "development-metrics.json.gz": labels,
        "development-conservative-metrics.json.gz": {
            **labels,
            "judgments": [
                {**row, "grade": min(row["grade"], 2)}
                if row["provenance"] != "frozen_prior_ai"
                else row
                for row in labels["judgments"]
            ],
        },
        "development-primary-sensitivity.json.gz": {
            **labels,
            "judgments": [
                {**row, "grade": 0}
                if row["provenance"] == "primary_codex_unblinded_source_review"
                else row
                for row in labels["judgments"]
            ],
        },
    }
    reproduced = []
    for name, judgments in variants.items():
        if not matches(evaluate(development, judgments, systems), read(ROOT / name)):
            raise ValueError(f"Metrics did not reproduce: {name}")
        reproduced.append(name)
    confirmation = read(ROOT / "confirmation-output.json.gz")
    judgments = read(ROOT / "confirmation-judgments.json.gz")
    actual = evaluate(confirmation, judgments, ["baseline", "verified_full"])
    expected = read(ROOT / "confirmation-metrics.json.gz")
    if not matches(actual, {key: expected[key] for key in actual}):
        raise ValueError("Confirmation metrics did not reproduce")
    reproduced.append("confirmation-metrics.json.gz")
    caps = {
        (row["query_id"], row["recipe_id"]): row["conservative_grade_cap"]
        for row in read(ROOT / "confirmation-source-audit.json")["audits"]
    }
    conservative = {
        **judgments,
        "judgments": [
            {**row, "grade": min(row["grade"], caps.get((row["query_id"], row["recipe_id"]), 3))}
            for row in judgments["judgments"]
        ],
    }
    if not matches(
        evaluate(confirmation, conservative, ["baseline", "verified_full"]),
        read(ROOT / "confirmation-source-sensitivity.json.gz"),
    ):
        raise ValueError("Source-audit sensitivity did not reproduce")
    reproduced.append("confirmation-source-sensitivity.json.gz")
    strict = {
        **judgments,
        "judgments": [
            {**row, "grade": min(row["grade"], 1)} if row.get("identity") != "yes" else row
            for row in judgments["judgments"]
        ],
    }
    if not matches(
        evaluate(confirmation, strict, ["baseline", "verified_full"]),
        read(ROOT / "confirmation-strict-variant-sensitivity.json.gz"),
    ):
        raise ValueError("Strict-variant sensitivity did not reproduce")
    reproduced.append("confirmation-strict-variant-sensitivity.json.gz")
    print(
        json.dumps(
            {
                "artifact_hashes_verified": len(manifest["files"]),
                "metric_absolute_tolerance": 1e-12,
                "metrics_reproduced": reproduced,
            }
        )
    )


if __name__ == "__main__":
    verify()
