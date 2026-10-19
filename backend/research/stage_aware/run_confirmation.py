"""Run one frozen serving policy; no planning, tuning or test-time alternatives."""

import argparse
import hashlib
import json
import time
from importlib.metadata import version
from pathlib import Path

from app.services.craving_pipeline import load_pipeline
from app.services.craving_plan import expand_candidates
from app.services.craving_reranker import INSTRUCTION as RERANK_INSTRUCTION
from app.services.craving_verifier import INSTRUCTION as VERIFY_INSTRUCTION
from research.semantic_upgrade.metrics import read
from research.stage_aware.run_gpu import write


class RecordingScorer:
    def __init__(self, scorer):
        self.scorer = scorer
        self.last = None
        self.milliseconds = 0.0

    def score(self, *args):
        started = time.perf_counter()
        self.last = self.scorer.score(*args)
        self.milliseconds = 1000 * (time.perf_counter() - started)
        return self.last


def truncation_counts(query, evidence, head, checked, coarse, verifier):
    small = coarse.scorer
    budget = small.max_length - len(small.prefix) - len(small.suffix)
    small_truncated = 0
    for rid in head:
        pair = (
            (f"<Instruct>: {RERANK_INSTRUCTION}\n<Query>: {query}\n<Document>: {evidence[rid]}")
            .replace("<|", "< ")
            .replace("|>", " >")
        )
        small_truncated += len(small.tokenizer.encode(pair, add_special_tokens=False)) > budget
    large = verifier.scorer
    tokenizer = large.planner.tokenizer
    raw = json.dumps({"craving": query}, ensure_ascii=False).replace("<|", "< ").replace("|>", " >")
    template = tokenizer.apply_chat_template(
        [
            {"role": "system", "content": VERIFY_INSTRUCTION},
            {"role": "user", "content": raw + "\nRecipe evidence: __RECIPE__"},
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    before, after = template.rsplit("__RECIPE__", 1)
    budget = large.max_length - sum(
        len(tokenizer.encode(text, add_special_tokens=False)) for text in [before, after]
    )
    large_truncated = sum(
        len(
            tokenizer.encode(
                evidence[rid].replace("<|", "< ").replace("|>", " >"), add_special_tokens=False
            )
        )
        > budget
        for rid in checked
    )
    return {
        "coarse_documents": len(head),
        "coarse_truncated": small_truncated,
        "verified_documents": len(checked),
        "verified_truncated": large_truncated,
    }


def run(input_path, selection_path, model_root, output_path):
    import torch

    root = Path(model_root)
    selection = read(selection_path)
    for name, expected in selection["source_hashes"].items():
        actual = hashlib.sha256((root / name).read_text().encode()).hexdigest()
        if actual != expected:
            raise ValueError(f"Changed frozen source: {name}")
    torch.set_num_threads(2)
    torch.manual_seed(20261019)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    payload = read(input_path)
    pipeline = load_pipeline(root / "model", root / "plan-model")
    coarse = pipeline.coarse = RecordingScorer(pipeline.coarse)
    verifier = pipeline.verifier = RecordingScorer(pipeline.verifier)
    documents = {int(rid): value["text"] for rid, value in payload["documents"].items()}
    names = {int(rid): value["name"] for rid, value in payload["documents"].items()}
    results = []
    metadata = {
        "selection_sha256": hashlib.sha256(Path(selection_path).read_bytes()).hexdigest(),
        "input_sha256": hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),
        "source_hashes": selection["source_hashes"],
        "device": torch.cuda.get_device_name(),
        "runtime": {name: version(name) for name in ["torch", "transformers", "tokenizers"]},
    }
    for query in payload["queries"]:
        if query["serving_guard"]:
            results.append({**query, "applied": False, "verified_full": query["baseline"]})
            continue
        started = time.perf_counter()
        ranked, priorities = pipeline.rank(query["text"], query["baseline"], documents, names)
        elapsed = 1000 * (time.perf_counter() - started)
        head = expand_candidates(query["text"], query["baseline"], documents, names)[:80]
        coarse_order = sorted(head, key=lambda rid: -round(coarse.last[0][head.index(rid)], 6))
        truncation = truncation_counts(
            query["text"], documents, head, coarse_order[:20], coarse, verifier
        )
        results.append(
            {
                **query,
                "applied": True,
                "verified_full": ranked,
                "priorities": priorities,
                "head": head,
                "condition_scores": coarse.last,
                "verifier_head": coarse_order[:20],
                "full_class_probs": verifier.last[1],
                "total_ms": elapsed,
                "coarse_ms": coarse.milliseconds,
                "verify_full_ms": verifier.milliseconds,
                "truncation": truncation,
            }
        )
        metadata["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        write(output_path, {"metadata": metadata, "results": results})
        print(
            json.dumps({"id": query["id"], "completed": len(results), "total_ms": round(elapsed)}),
            flush=True,
        )
    write(output_path, {"metadata": metadata, "results": results})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["input", "selection", "model-root", "output"]:
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    run(args.input, args.selection, args.model_root, args.output)
