"""Re-score the actual truncated GPU shortlist inputs on the frozen development run."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services.craving_pipeline import load_pipeline
from research.culinary_cards.ceiling_context import measure
from research.culinary_cards.run_ablation import BACKEND, read, sha, validate_order


def replay(args):
    coverage = measure(args.baseline, args.models, applied_only=True)
    baseline = read(args.baseline)
    checkpoint = read(args.checkpoint)
    signature = checkpoint["signature"]
    if signature["baseline_sha256"] != sha(args.baseline) or any(
        sha(BACKEND / "app/services" / name) != expected
        for name, expected in signature["source_sha256"].items()
    ):
        raise ValueError("Comparator baseline or implementation differs from the saved run")
    short = {p["query_id"] for p in coverage["coarse_clipped_inputs"]}
    if coverage["verifier"]["pairs_over_limit"] or coverage["coarse"]["max_tokens"] > 2048:
        raise ValueError("An input exceeds the full-context rerun limit")
    documents = {int(i): d["text"] for i, d in baseline["documents"].items()}
    names = {int(i): d["name"] for i, d in baseline["documents"].items()}
    pipeline = load_pipeline(args.models / "reranker", args.models / "verifier") if short else None
    if pipeline:
        pipeline.coarse.max_length = 2048
    if set(checkpoint["results"]) != {q["id"] for q in baseline["results"]}:
        raise ValueError("Incomplete comparator checkpoint")
    reruns = []
    for row in baseline["results"]:
        prior = checkpoint["results"][row["id"]]
        validate_order(row["eligible"], prior["ranking"])
        if row["id"] in short:
            if not prior["applied"]:
                raise ValueError(
                    "A truncated model input must have reached the original comparator"
                )
            updated, _ = pipeline.rank(row["text"], row["rankings"]["arm0"], documents, names)
            validate_order(row["eligible"], updated)
            reruns.append(
                {
                    "query_id": row["id"],
                    "old_top_five": prior["ranking"][:5],
                    "new_top_five": updated[:5],
                    "changed_positions": sum(
                        a != b for a, b in zip(prior["ranking"], updated, strict=True)
                    ),
                    "ranking": updated,
                }
            )
    return {
        "checkpoint_sha256": sha(args.checkpoint),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "evidence_class": (
            "development sensitivity with the same sources, queries, weights and shortlist"
        ),
        "context": coverage,
        "rerun_limit": 2048,
        "unchanged_input_orders_reused": len(checkpoint["results"]) - len(reruns),
        "reruns": reruns,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "checkpoint", "models", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path")
    report = replay(args)
    with args.output.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(report, output, separators=(",", ":"))
        output.write("\n")
