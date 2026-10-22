"""Verify published public artifacts and recompute metrics without GPU or network."""

import argparse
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
            if metric(order, row["teacher"]["labels"]) != row["metrics"][name]:
                raise ValueError("Metric mismatch")
    selected = [q for q in payload["queries"] if q["split"] == "test"]
    summary = summarize(selected, evaluation["results"])
    if summary != read(ROOT / "evaluation-summary.json"):
        raise ValueError("Summary/cluster-bootstrap reproduction mismatch")
    print(
        {
            "verified_artifacts": len(manifest),
            "fitting_examples": counts,
            "heldout_queries": len(selected),
            "metrics_exactly_reproduced": True,
            "gpu_used": False,
            "network_used": False,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", type=Path)
    args = parser.parse_args()
    restore(args.restore) if args.restore else verify()
