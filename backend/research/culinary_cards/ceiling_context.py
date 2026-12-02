"""Measure full source input lengths for the existing two Qwen comparator stages."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services import craving_reranker as coarse
from app.services import craving_verifier as verifier
from app.services.craving_plan import expand_candidates
from research.culinary_cards.run_ablation import read


def measure(baseline, models, *, applied_only=False):
    from transformers import AutoTokenizer

    run = read(baseline)
    tokenizers = {
        stage: AutoTokenizer.from_pretrained(models / stage, local_files_only=True)
        for stage in ("reranker", "verifier")
    }
    small, large = tokenizers.values()
    documents = {int(key): row["text"] for key, row in run["documents"].items()}
    names = {int(key): row["name"] for key, row in run["documents"].items()}
    safe = {k: v.replace("<|", "< ").replace("|>", " >") for k, v in documents.items()}
    lengths = {
        key: len(large.encode(value, add_special_tokens=False)) for key, value in safe.items()
    }
    overhead = sum(
        len(small.encode(part, add_special_tokens=False)) for part in (coarse.PREFIX, coarse.SUFFIX)
    )
    peaks = [0, 0]
    clipped = [0, 0]
    pairs = 0
    clipped_inputs = []
    for row in run["results"]:
        if row["historical_guard"] or row["current_guard"] or not row["eligible"]:
            continue
        query = row["text"]
        raw = (
            json.dumps({"craving": query}, ensure_ascii=False)
            .replace("<|", "< ")
            .replace("|>", " >")
        )
        template = large.apply_chat_template(
            [
                {"role": "system", "content": verifier.INSTRUCTION},
                {"role": "user", "content": raw + "\nRecipe evidence: __RECIPE__"},
            ],
            tokenize=False,
            add_generation_prompt=True,
        )
        fixed = sum(
            len(large.encode(s, add_special_tokens=False)) for s in template.rsplit("__RECIPE__", 1)
        )
        prefix = f"<Instruct>: {coarse.INSTRUCTION}\n<Query>: {query}\n<Document>: "
        prefix = prefix.replace("<|", "< ").replace("|>", " >")
        inspected = (
            expand_candidates(query, row["rankings"]["arm0"], documents, names)[:80]
            if applied_only
            else row["eligible"]
        )
        for start in range(0, len(inspected), 48):
            ids = inspected[start : start + 48]
            small_sizes = small(
                [prefix + safe[key] for key in ids],
                add_special_tokens=False,
                truncation=False,
                padding=False,
                return_length=True,
            )["length"]
            for key, size in zip(ids, small_sizes, strict=True):
                sizes = (size + overhead, fixed + lengths[key])
                if applied_only and sizes[0] > 1536:
                    clipped_inputs.append(
                        {"query_id": row["id"], "recipe_id": key, "tokens": sizes[0]}
                    )
                for i, limit in enumerate((1536, 2048)):
                    peaks[i] = max(peaks[i], sizes[i])
                    clipped[i] += int(sizes[i] > limit)
            pairs += len(ids)
    return {
        "baseline_sha256": hashlib.sha256(baseline.read_bytes()).hexdigest(),
        "recipes": len(documents),
        "longest_recipe_evidence_chars": max(map(len, documents.values())),
        "eligible_pairs_for_unguarded_queries": pairs,
        "scope": "Actual coarse-stage inputs. Verifier sizes cover the entire coarse shortlist."
        if applied_only
        else (
            "Every eligible source for each unguarded request. "
            "The GPU reranks at most 80 and verifies at most 20."
        ),
        **({"coarse_clipped_inputs": clipped_inputs} if applied_only else {}),
        "coarse": {"limit": 1536, "max_tokens": peaks[0], "pairs_over_limit": clipped[0]},
        "verifier": {"limit": 2048, "max_tokens": peaks[1], "pairs_over_limit": clipped[1]},
        "tokenizers": {
            stage: hashlib.sha256((models / stage / "tokenizer.json").read_bytes()).hexdigest()
            for stage in tokenizers
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "models", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--applied-only", action="store_true")
    args = parser.parse_args()
    result = measure(args.baseline, args.models, applied_only=args.applied_only)
    args.output.write_bytes((json.dumps(result, indent=2) + "\n").encode())
