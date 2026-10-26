"""Freeze public requests and real production baseline orders before GPU labels."""

import argparse
from collections import Counter
from pathlib import Path

from research.cpu_distillation.data import ROOT, digest, overlap, read, words, write


def prior_queries(backend):
    paths = [
        backend / "research/semantic_upgrade" / f"queries-{part}.json"
        for part in ["development", "held-out"]
    ]
    paths += [
        backend / "research/stage_aware" / name
        for name in ["development-corrected-input.json.gz", "confirmation-input.json.gz"]
    ]
    result = []
    for path in paths:
        value = read(path)
        rows = value.get("queries", []) if isinstance(value, dict) else value
        if isinstance(value, dict) and "groups" in value:
            rows = [q for group in value["groups"] for q in group.get("queries", [])]
        for row in rows:
            if isinstance(row, str):
                result.append(row)
            if isinstance(row, dict):
                query = row.get("text", row.get("query", row.get("craving")))
                if isinstance(query, str):
                    result.append(query)
    return result


def run(directory):
    from app.services import semantic
    from research.human_study.engine import prepare_search

    if (directory / "payload.json.gz").exists():
        raise ValueError("Refusing to replace frozen public inputs")
    drafts = read(directory / "draft-queries.json")
    documents = read(directory / "documents.json.gz")
    previous = [set(words(q)) for q in prior_queries(ROOT.parents[1])]
    excluded, accepted, seen = [], [], set()
    for row in drafts:
        query = row["text"]
        normalized = " ".join(words(query))
        reason = None
        if semantic.query_status(query) is not None:
            reason = "existing_serving_guard"
        elif normalized in seen:
            reason = "duplicate_draft"
        elif any(overlap(set(words(query)), old) >= 0.75 for old in previous):
            reason = "near_consumed_public_query"
        for other in accepted:
            if row["split"] == other["split"]:
                continue
            a, b = words(query), words(other["text"])
            shared = set(zip(*(a[i:] for i in range(8)), strict=False)) & set(
                zip(*(b[i:] for i in range(8)), strict=False)
            )
            if overlap(set(a), set(b)) >= 0.75 or shared:
                reason = "cross_split_near_query_or_long_phrase"
                break
        if reason:
            excluded.append({"id": row["id"], "reason": reason})
        else:
            seen.add(normalized)
            accepted.append(row)
    for kind in ["train", "validation", "test"]:
        if (
            len({q["group"] for q in accepted if q["split"] == kind})
            < {"train": 40, "validation": 6, "test": 12}[kind]
        ):
            raise ValueError("Too few fresh groups; inspect drafting without model outcomes")
    baselines = {}
    for index, row in enumerate(accepted):
        prepared = prepare_search({"budget": None, "recipe_scope": "all", "craving": row["text"]})
        if prepared["gpu_input"] is None:
            raise ValueError("Guarded request reached scoring freeze")
        order = prepared["baseline_order"]
        if set(map(str, order)) != set(documents):
            raise ValueError("Changed authoritative Phase 1 candidates")
        baselines[row["id"]] = order
        if index % 25 == 0:
            print({"baseline_queries_prepared": index + 1}, flush=True)
    payload = {
        "queries": accepted,
        "documents": documents,
        "baseline_orders": baselines,
        "source_freeze": read(directory / "source-freeze.json"),
    }
    write(directory / "queries.json", accepted)
    write(directory / "queries-trainval.json", [q for q in accepted if q["split"] != "test"])
    write(directory / "queries-test.json", [q for q in accepted if q["split"] == "test"])
    write(directory / "payload.json.gz", payload)
    write(directory / "query-exclusions.json", excluded)
    report = {
        "payload_sha256": digest((directory / "payload.json.gz").read_bytes()),
        "accepted_by_split": dict(Counter(q["split"] for q in accepted)),
        "groups_by_split": {
            s: len({q["group"] for q in accepted if q["split"] == s})
            for s in ["train", "validation", "test"]
        },
        "exclusions": excluded,
        "human_training_examples": 0,
        "source_hashes": {
            str(p.relative_to(ROOT.parents[1])): digest(p.read_text(encoding="utf-8").encode())
            for p in sorted(ROOT.glob("*.py"))
        },
        "frozen_teacher_sources": {
            p.name: digest(p.read_text(encoding="utf-8").encode())
            for p in (ROOT.parents[1] / "app/services").glob("craving_*.py")
        },
        "policy": "offline-qwen-distillation-v1",
    }
    write(directory / "input-freeze.json", report)
    print(
        {
            k: v
            for k, v in report.items()
            if k in ["accepted_by_split", "groups_by_split", "payload_sha256"]
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    run(parser.parse_args().directory)
