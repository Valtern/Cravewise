"""Same pinned models and ranking policy, smaller batches for a 12 GB laptop."""

import hashlib
import time
from pathlib import Path


def load(directory: Path):
    import torch

    from app.services.craving_pipeline import CravingPipeline
    from app.services.craving_plan import LocalQueryPlanner
    from app.services.craving_reranker import LocalReranker
    from app.services.craving_verifier import LocalRecipeVerifier

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required; CPU substitution is disabled")
    torch.backends.cuda.matmul.allow_tf32 = False
    planner = LocalQueryPlanner(directory / "verifier", device="cuda")
    coarse = LocalReranker(directory / "reranker", device="cuda", batch_size=1)
    return CravingPipeline(coarse, LocalRecipeVerifier(planner, batch_size=1))


def rank(pipeline, payload):
    import torch
    import transformers

    from app.services.craving_pipeline import POLICY
    from app.services.craving_plan import MODEL_ID, MODEL_REVISION
    from app.services.craving_reranker import MODEL_ID as COARSE
    from app.services.craving_reranker import MODEL_REVISION as REVISION

    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    evidence = {int(k): v for k, v in payload["evidence"].items()}
    names = {int(k): v for k, v in payload["names"].items()}
    # Every new comparison executes the model. No recorded experiment ranks or
    # prior participant result is substituted, even for repeated cravings.
    pipeline.cache.clear()
    order, _ = pipeline.rank(payload["query"], payload["order"], evidence, names)
    return {
        "order": order,
        "metadata": {
            "policy": POLICY,
            "live_inference": True,
            "runtime_cache_hit": False,
            "adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "device": torch.cuda.get_device_name(0),
            "dtype": "float16",
            "attention": "sdpa",
            "coarse_batch_size": 1,
            "verifier_batch_size": 1,
            "coarse_model": COARSE,
            "coarse_revision": REVISION,
            "verifier_model": MODEL_ID,
            "verifier_revision": MODEL_REVISION,
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "elapsed_ms": round(1000 * (time.perf_counter() - started), 3),
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        },
    }
