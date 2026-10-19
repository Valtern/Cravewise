"""Run the frozen learned reranker on an explicitly uploaded public-food payload.

Colab: install transformers==4.57.6, upload this file, craving_reranker.py,
prepare_reranker.py and the payload. Run main with explicit absolute paths.
No database, private credentials, remote API inference or recipe generation.
"""

import argparse
import gzip
import hashlib
import importlib.util
import json
import platform
import time
from importlib.metadata import version
from pathlib import Path


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    Path(path).write_bytes(gzip.compress(raw, mtime=0))


def run(payload_path, module_path, model_dir, output_path):
    import torch

    payload = json.loads(gzip.decompress(Path(payload_path).read_bytes()))
    raw_source = Path(module_path).read_text().encode()
    if hashlib.sha256(raw_source).hexdigest() != payload["reranker_source_sha256"]:
        raise ValueError("Changed frozen reranker source")
    spec = importlib.util.spec_from_file_location("craving_reranker", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    torch.set_num_threads(2)
    torch.manual_seed(20261019)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    started = time.perf_counter()
    scorer = module.LocalReranker(Path(model_dir), device="cuda")
    metadata = {
        "model": module.MODEL_ID,
        "revision": module.MODEL_REVISION,
        "instruction": module.INSTRUCTION,
        "source_sha256": hashlib.sha256(raw_source).hexdigest(),
        "payload_sha256": hashlib.sha256(Path(payload_path).read_bytes()).hexdigest(),
        "max_length": scorer.max_length,
        "batch_size": scorer.batch_size,
        "device": torch.cuda.get_device_name(),
        "platform": platform.platform(),
        "runtime": {name: version(name) for name in ["torch", "transformers", "tokenizers"]},
        "load_seconds": time.perf_counter() - started,
    }
    documents = {int(key): value["text"] for key, value in payload["documents"].items()}
    results = []
    cache = {}

    def score(queries, texts):
        # The full-query channel is computed once and reused for both comparisons.
        result = []
        for query in queries:
            keys = [(query, hashlib.sha256(text.encode()).hexdigest()) for text in texts]
            missing = [
                (key, text) for key, text in zip(keys, texts, strict=True) if key not in cache
            ]
            if missing:
                values = scorer.score([query], [text for _, text in missing])[0]
                cache.update((key, value) for (key, _), value in zip(missing, values, strict=True))
            result.append([cache[key] for key in keys])
        return result

    for query in payload["queries"]:
        started = time.perf_counter()
        order, values = module.rerank_order(
            query["text"],
            query["baseline"],
            documents,
            score,
            grouped=False,
        )
        full_ms = 1000 * (time.perf_counter() - started)
        started = time.perf_counter()
        grouped, group_values = module.rerank_order(
            query["text"],
            query["baseline"],
            documents,
            score,
            grouped=True,
        )
        row = {
            **query,
            "full_query": order,
            "grouped": grouped,
            "full_scores": values,
            "group_scores": group_values,
            "groups": module.grouped_queries(query["text"]),
            "full_ms": full_ms,
            "additional_group_ms": 1000 * (time.perf_counter() - started),
        }
        results.append(row)
        metadata["gpu_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        write(output_path, {"metadata": metadata, "results": results})
        print(
            json.dumps(
                {
                    "query": query["id"],
                    "full_ms": round(full_ms),
                    "groups": len(row["groups"]),
                    "completed": len(results),
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
    write(output_path, {"metadata": metadata, "results": results})
    print(f"Complete: {len(results)} queries; {len(cache)} unique scored pairs", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--module", required=True, type=Path)
    parser.add_argument("--model-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run(args.input, args.module, args.model_dir, args.output)
