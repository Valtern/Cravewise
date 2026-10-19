"""A100 development comparison: monolithic versus grounded condition checks."""

import argparse
import gzip
import hashlib
import json
import time
from pathlib import Path

from app.services.craving_plan import (
    MODEL_REVISION as PLAN_REVISION,
)
from app.services.craving_plan import (
    LocalQueryPlanner,
    condition_queries,
    conjunction_scores,
    expand_candidates,
)
from app.services.craving_reranker import LocalReranker
from research.stage_aware.run_gpu import write


def run(input_path, model_root, output_path, *, pilot=False, models=None):
    import torch

    payload = json.loads(gzip.decompress(Path(input_path).read_bytes()))
    root = Path(model_root)
    documents = {int(key): value["text"] for key, value in payload["documents"].items()}
    names = {int(key): value["name"] for key, value in payload["documents"].items()}
    started = time.perf_counter()
    planner, scorer = (
        models
        if models
        else (LocalQueryPlanner(root / "plan-model"), LocalReranker(root / "model", device="cuda"))
    )
    metadata = {
        "plan_revision": PLAN_REVISION,
        "load_seconds": time.perf_counter() - started,
        "device": torch.cuda.get_device_name(),
        "input_sha256": hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),
        "source_hashes": {
            name: hashlib.sha256((root / name).read_text().encode()).hexdigest()
            for name in [
                "app/services/craving_plan.py",
                "app/services/craving_reranker.py",
                "research/stage_aware/run_planned.py",
            ]
        },
    }
    result = []
    queries = payload["queries"]
    if pilot:
        queries = [
            q for q in queries if q["id"] in ["acceptance-1", "acceptance-2", "acceptance-3"]
        ]
    else:
        queries = sorted(queries, key=lambda q: (not q["id"].startswith("acceptance"), q["id"]))
    for query in queries:
        started = time.perf_counter()
        plan, raw = planner.plan(query["text"])
        plan_ms = 1000 * (time.perf_counter() - started)
        order = expand_candidates(query["text"], query["baseline"], documents, names)
        head = order[:80]
        checks = condition_queries(query["text"], plan)
        started = time.perf_counter()
        matrix = scorer.score(checks, [documents[key] for key in head])
        values = conjunction_scores(matrix)
        full = (
            sorted(head, key=lambda key: -round(matrix[0][head.index(key)], 6)) + order[len(head) :]
        )
        combined = (
            sorted(head, key=lambda key: -round(values[head.index(key)], 6)) + order[len(head) :]
        )
        row = {
            **query,
            "full_union": full,
            "planned": combined,
            "plan": plan,
            "raw_plan": raw,
            "checks": checks,
            "head": head,
            "condition_scores": matrix,
            "plan_ms": plan_ms,
            "score_ms": 1000 * (time.perf_counter() - started),
        }
        result.append(row)
        metadata["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        write(output_path, {"metadata": metadata, "results": result})
        print(
            json.dumps(
                {
                    "id": query["id"],
                    "plan": plan,
                    "plan_ms": round(plan_ms),
                    "top": [
                        (names[key], round(values[head.index(key)], 3)) for key in combined[:3]
                    ],
                    "completed": len(result),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    print(f"Complete: {len(result)} planned requests", flush=True)
    return planner, scorer


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--model-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--pilot", action="store_true")
    args = parser.parse_args()
    run(args.input, args.model_root, args.output, pilot=args.pilot)
