"""Record the unchanged frozen Qwen pipeline and actual four-class judgments."""

import gc
import random
import time

from research.cpu_distillation.data import SEED, digest, read, write


class Capture:
    def __init__(self, scorer):
        self.scorer, self.calls = scorer, []

    def score(self, *args, **kwargs):
        value = self.scorer.score(*args, **kwargs)
        self.calls.append((args, value))
        return value


def provision(root):
    from huggingface_hub import hf_hub_download

    from app.services import craving_plan, craving_reranker

    for label, module in [("reranker", craving_reranker), ("verifier", craving_plan)]:
        directory = root / label
        for filename in module.MODEL_FILES:
            hf_hub_download(
                module.MODEL_ID,
                filename,
                revision=module.MODEL_REVISION,
                local_dir=directory,
                token=False,
            )
    return root


def load(root):
    import torch

    from app.services.craving_pipeline import CravingPipeline
    from app.services.craving_plan import LocalQueryPlanner
    from app.services.craving_reranker import LocalReranker
    from app.services.craving_verifier import LocalRecipeVerifier

    if not torch.cuda.is_available() or "A100" not in torch.cuda.get_device_name():
        raise RuntimeError("Explicitly authorized Colab A100 is required")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    planner = LocalQueryPlanner(root / "verifier", device="cuda")
    coarse = Capture(LocalReranker(root / "reranker", device="cuda", batch_size=1))
    verifier = Capture(LocalRecipeVerifier(planner, batch_size=1))
    return CravingPipeline(coarse, verifier)


def run_query(pipeline, query, order, documents, *, extra_ids=()):
    import torch

    evidence = {rid: documents[str(rid)]["evidence"] for rid in order}
    names = {rid: documents[str(rid)]["name"] for rid in order}
    lookup = {text: rid for rid, text in evidence.items()}
    if len(lookup) != len(evidence):
        raise ValueError("Identical evidence requires explicit duplicate review")
    pipeline.coarse.calls.clear()
    pipeline.verifier.calls.clear()
    pipeline.cache.clear()
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    ranked, priorities = pipeline.rank(query, order, evidence, names)
    if set(ranked) != set(order) or len(ranked) != len(order):
        raise ValueError("Teacher changed feasible candidates")
    coarse_args, coarse_matrix = pipeline.coarse.calls[0]
    verified_args, (_, probabilities) = pipeline.verifier.calls[0]
    labels = {
        str(lookup[text]): row for text, row in zip(verified_args[1], probabilities, strict=True)
    }
    extras = [rid for rid in dict.fromkeys(extra_ids) if str(rid) not in labels]
    if any(rid not in evidence for rid in extras):
        raise ValueError("Ineligible extra teacher candidate")
    if extras:
        _, rows = pipeline.verifier.score(query, [evidence[rid] for rid in extras])
        labels.update({str(rid): row for rid, row in zip(extras, rows, strict=True)})
    return {
        "order": ranked,
        "priorities": priorities,
        "labels": labels,
        "coarse_scores": {
            str(lookup[text]): score
            for text, score in zip(coarse_args[1], coarse_matrix[0], strict=True)
        },
        "verified_head": [lookup[text] for text in verified_args[1]],
        "extra_candidates": extras,
        "elapsed_seconds": time.perf_counter() - started,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
    }


def metadata():
    import torch
    import transformers

    from app.services.craving_pipeline import POLICY
    from app.services.craving_plan import MODEL_ID, MODEL_REVISION
    from app.services.craving_reranker import MODEL_ID as COARSE
    from app.services.craving_reranker import MODEL_REVISION as COARSE_REV

    return {
        "policy": POLICY,
        "device": torch.cuda.get_device_name(),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "dtype": "float16",
        "attention": "sdpa",
        "tf32": False,
        "coarse_batch": 1,
        "verifier_batch": 1,
        "coarse_model": COARSE,
        "coarse_revision": COARSE_REV,
        "verifier_model": MODEL_ID,
        "verifier_revision": MODEL_REVISION,
        "labels": "actual A/B/C/D token softmax",
    }


def trainval(directory, root):
    payload = read(directory / "payload.json.gz")
    documents = payload["documents"]
    selected = read(directory / "queries-trainval.json")
    output = directory / "teacher-trainval.json.gz"
    if output.exists():
        raise ValueError("Refusing to overwrite teacher observations")
    started = time.perf_counter()
    pipeline = load(root)
    load_seconds = time.perf_counter() - started
    results = {}
    for query in selected:
        full = payload["baseline_orders"][query["id"]]
        if query["split"] == "train":
            order = [
                rid
                for rid in full
                if documents[str(rid)]["split"] == "train"
                and documents[str(rid)]["source"] in {"basedcooking", "howtocook"}
            ]
        else:
            order = [rid for rid in full if documents[str(rid)]["split"] != "test"]
        rng = random.Random(SEED + query["anchor_id"])
        uniform = rng.sample(order, min(3, len(order)))
        extras = [query["anchor_id"], *order[:8], *uniform]
        result = run_query(pipeline, query["text"], order, documents, extra_ids=extras)
        result["sample_roles"] = {
            "anchor": query["anchor_id"],
            "baseline_hard": order[:8],
            "uniform_sample": uniform,
        }
        result["query_sha256"] = digest(query["text"].encode())
        results[query["id"]] = result
        write(
            output,
            {
                "metadata": metadata(),
                "load_seconds": load_seconds,
                "results": results,
                "complete": len(results) == len(selected),
                "documents_sha256": digest(documents),
                "queries_sha256": digest(selected),
            },
        )
        print(
            {
                "teacher_trainval_done": len(results),
                "total": len(selected),
                "last_seconds": result["elapsed_seconds"],
            },
            flush=True,
        )
    del pipeline
    gc.collect()
    import torch

    torch.cuda.empty_cache()
    return {
        "queries": len(results),
        "rows": sum(len(r["labels"]) for r in results.values()),
        "seconds": time.perf_counter() - started,
        "sha256": digest(output.read_bytes()),
    }
