"""Small real-model laptop acceptance check; no human-quality benchmark claims."""

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "backend"))
os.environ.update(
    {
        "SEMANTIC_VERIFIER_ENABLED": "false",
        "SEMANTIC_MODEL_DIR": str(ROOT.parent / "backend/.semantic-model"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "TOKENIZERS_PARALLELISM": "false",
    }
)

from local_pipeline import load, rank  # noqa: E402 - offline environment must precede imports

from research.human_study.engine import complete_pair, prepare_search  # noqa: E402

if __name__ == "__main__":
    import torch

    free, total = torch.cuda.mem_get_info()
    started = time.perf_counter()
    pipeline = load(ROOT / ".sites-runtime/models")
    report = {
        "free_before": free,
        "device_total": total,
        "load_seconds": time.perf_counter() - started,
        "queries": [],
    }
    for query in [
        "I want pineapple pizza but make it less cheesy",
        "crispy chicken with creamy sauce",
        "spicy tomato soup but not too sour",
    ]:
        prepared = prepare_search({"budget": None, "recipe_scope": "all", "craving": query})
        result = complete_pair(prepared, rank(pipeline, prepared["gpu_input"]))
        names = {r["id"]: r["name"] for r in result["recipes"]}
        report["queries"].append(
            {
                "craving": query,
                "feasible": len(result["baseline_order"]),
                "minilm_top5": [names[r] for r in result["baseline_order"][:5]],
                "gpu_top5": [names[r] for r in result["gpu_order"][:5]],
                "metadata": result["metadata"],
                "gpu_metadata": result["gpu_metadata"],
            }
        )
        print(json.dumps(report["queries"][-1], ensure_ascii=False), flush=True)
    empty = prepare_search(
        {"budget": 0, "cook_now": True, "available_ingredients": [], "craving": "crispy chicken"}
    )
    assert not empty["baseline_order"] and not empty["gpu_input"]
    report["strict_empty_pantry_zero_budget"] = "zero candidates, GPU correctly skipped"
    output = ROOT / ".sites-runtime/laptop-fit-check.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Real fit check saved: " + str(output), flush=True)
