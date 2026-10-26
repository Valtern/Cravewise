"""Verify published public artifacts and recompute metrics without GPU or network."""

import argparse
import math
from pathlib import Path

from research.cpu_distillation.data import ROOT, digest, read, write
from research.cpu_distillation.evaluate import metric, summarize
from research.cpu_distillation.train import examples, validate_artifact, validate_audit


def restore(destination):
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Restore needs an empty directory; never overwrite observations")
    payload = read(ROOT / "input.json.gz")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "payload.json.gz").write_bytes((ROOT / "input.json.gz").read_bytes())
    write(destination / "documents.json.gz", payload["documents"])
    for split, filename in [("test", "queries-test.json"), ("trainval", "queries-trainval.json")]:
        write(
            destination / filename,
            [q for q in payload["queries"] if (q["split"] == "test") == (split == "test")],
        )
    for name in [
        "input-freeze.json",
        "source-freeze.json",
        "teacher-trainval.json.gz",
        "training-audit.json",
        "evaluation.json.gz",
        "evaluation-summary.json",
    ]:
        if (ROOT / name).exists():
            (destination / name).write_bytes((ROOT / name).read_bytes())


def verify():
    manifest = read(ROOT / "artifact-hashes.json")
    for name, expected in manifest.items():
        if digest((ROOT / name).read_bytes()) != expected:
            raise ValueError(f"Artifact checksum mismatch: {name}")
    payload = read(ROOT / "input.json.gz")
    if (
        digest((ROOT / "input.json.gz").read_bytes())
        != read(ROOT / "input-freeze.json")["payload_sha256"]
    ):
        raise ValueError("Pre-labeling input freeze mismatch")
    queries = [q for q in payload["queries"] if q["split"] != "test"]
    teacher = read(ROOT / "teacher-trainval.json.gz")
    audit = read(ROOT / "training-audit.json")
    validate_artifact(teacher, queries, payload["documents"])
    validate_audit(
        audit,
        teacher,
        payload["documents"],
        digest((ROOT / "teacher-trainval.json.gz").read_bytes()),
    )
    counts = {
        split: dict(
            zip(
                ["soft_pairs", "margin_triples"],
                map(
                    len,
                    examples(
                        teacher["results"], queries, payload["documents"], split, audit["excluded"]
                    ),
                ),
                strict=True,
            )
        )
        for split in ["train", "validation"]
    }
    evaluation = read(ROOT / "evaluation.json.gz")
    if not evaluation.get("complete"):
        raise ValueError("Incomplete held-out evaluation")
    for qid, row in evaluation["results"].items():
        for name, order in row["orders"].items():
            baseline = payload["baseline_orders"][qid]
            if len(order) != len(baseline) or set(order) != set(baseline):
                raise ValueError("Changed Phase 1 membership")
            equivalent(metric(order, row["teacher"]["labels"]), row["metrics"][name])
    selected = [q for q in payload["queries"] if q["split"] == "test"]
    summary = summarize(selected, evaluation["results"])
    equivalent(summary, read(ROOT / "evaluation-summary.json"))
    print(
        {
            "verified_artifacts": len(manifest),
            "fitting_examples": counts,
            "heldout_queries": len(selected),
            "metrics_reproduced": True,
            "absolute_float_tolerance": 1e-12,
            "gpu_used": False,
            "network_used": False,
        }
    )


def equivalent(first, second):
    """Integer counts are exact; libm log2 differs by a few ULPs on Windows/Linux."""
    if isinstance(first, dict) and isinstance(second, dict):
        if first.keys() != second.keys():
            raise ValueError("Reproduction keys differ")
        for key in first:
            equivalent(first[key], second[key])
    elif isinstance(first, list) and isinstance(second, list):
        if len(first) != len(second):
            raise ValueError("Reproduction length differs")
        for left, right in zip(first, second, strict=True):
            equivalent(left, right)
    elif isinstance(first, float) and isinstance(second, float):
        if not (
            math.isfinite(first)
            and math.isfinite(second)
            and math.isclose(first, second, rel_tol=0, abs_tol=1e-12)
        ):
            raise ValueError("Reproduced metric differs beyond 1e-12")
    elif type(first) is not type(second) or first != second:
        raise ValueError("Reproduction value differs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", type=Path)
    args = parser.parse_args()
    restore(args.restore) if args.restore else verify()
