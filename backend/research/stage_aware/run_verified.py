"""Compare complete-source classification with and without quoted query plans."""

import argparse
import gzip
import hashlib
import json
import time
from pathlib import Path

from app.services.craving_plan import LocalQueryPlanner
from app.services.craving_verifier import LocalRecipeVerifier
from research.stage_aware.run_gpu import write


def run(input_path, planned_path, model_root, output_path, *, planner=None):
    import torch

    root = Path(model_root)
    payload = json.loads(gzip.decompress(Path(input_path).read_bytes()))
    initial = json.loads(gzip.decompress(Path(planned_path).read_bytes()))
    planner = planner or LocalQueryPlanner(root / "plan-model")
    verifier = LocalRecipeVerifier(planner)
    metadata = {
        "device": torch.cuda.get_device_name(),
        "verifier_length": verifier.max_length,
        "verifier_batch_size": verifier.batch_size,
        "source_hashes": {
            name: hashlib.sha256((root / name).read_text().encode()).hexdigest()
            for name in [
                "app/services/craving_verifier.py",
                "app/services/craving_plan.py",
                "research/stage_aware/run_verified.py",
            ]
        },
    }
    results = []
    for query in initial["results"]:
        head = query["full_union"][:20]
        documents = [payload["documents"][str(key)]["text"] for key in head]
        started = time.perf_counter()
        full, full_probabilities = verifier.score(query["text"], documents)
        full_ms = 1000 * (time.perf_counter() - started)
        started = time.perf_counter()
        planned, plan_probabilities = (
            verifier.score(query["text"], documents, plan=query["plan"])
            if query["plan"]
            else (full, full_probabilities)
        )
        full_values = dict(zip(head, full, strict=True))
        plan_values = dict(zip(head, planned, strict=True))
        full_order = (
            sorted(head, key=lambda key: -round(full_values[key], 6)) + query["full_union"][20:]
        )
        plan_order = (
            sorted(head, key=lambda key: -round(plan_values[key], 6)) + query["full_union"][20:]
        )
        results.append(
            {
                **query,
                "verified_full": full_order,
                "verified_plan": plan_order,
                "verifier_head": head,
                "full_class_probs": full_probabilities,
                "plan_class_probs": plan_probabilities,
                "verify_full_ms": full_ms,
                "verify_plan_additional_ms": 1000 * (time.perf_counter() - started),
            }
        )
        metadata["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        write(output_path, {"metadata": metadata, "results": results})
        print(
            json.dumps(
                {
                    "id": query["id"],
                    "full_ms": round(full_ms),
                    "full": [payload["documents"][str(key)]["name"] for key in full_order[:2]],
                    "plan": [payload["documents"][str(key)]["name"] for key in plan_order[:2]],
                    "completed": len(results),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    return planner


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["input", "planned", "model-root", "output"]:
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    run(args.input, args.planned, args.model_root, args.output)
