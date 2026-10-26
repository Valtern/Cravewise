"""Reproduce development-only CPU ablations using public frozen evidence."""

import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

from research.human_feedback.fusion import POLICY, fuse, sparse_order
from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import read

HERE = Path(__file__).parent
BACKEND = HERE.parents[1]
STAGE = HERE.parent / "stage_aware"
SYSTEMS = ["baseline", "dense_body", "dense_title", "dense_body_title", "verified_full"]


def sha(path):
    # Git's Windows CRLF checkout must not invalidate an unchanged policy.
    raw = (
        path.read_text(encoding="utf-8").encode()
        if path.suffix in {".py", ".md"}
        else path.read_bytes()
    )
    return hashlib.sha256(raw).hexdigest()


def prepare(destination):
    """Create a fresh reproduction folder without replacing the frozen experiment."""
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("Preparation requires an empty output directory")
    destination.mkdir(parents=True, exist_ok=True)
    source = read(STAGE / "development-corrected-input.json.gz")
    original = read(STAGE / "development-corrected-output.json.gz")
    gpu = {row["id"]: row["verified_full"] for row in original["results"]}
    selected = {}
    for row in source["queries"]:
        if row["language"] == "en" and row["serving_guard"] is None and row["kind"] != "acceptance":
            selected.setdefault(row["group"], row)
    inputs = {"queries": list(selected.values()), "documents": source["documents"]}
    write(destination / "polish-input.json.gz", inputs, compressed=True)
    freeze = {
        "policy": POLICY,
        "groups": len(selected),
        "source_snapshot_sha256": source["snapshot_sha256"],
        "development_only": True,
        "human_queries_used": 0,
        "input_sha256": sha(destination / "polish-input.json.gz"),
        "source_sha256": sha(HERE / "fusion.py"),
        "protocol_sha256": sha(BACKEND.parent / "docs/research/retrieval-polish-protocol.md"),
        "source_input_sha256": sha(STAGE / "development-corrected-input.json.gz"),
        "source_output_sha256": sha(STAGE / "development-corrected-output.json.gz"),
    }
    write(destination / "polish-freeze.json", freeze)
    results, elapsed = [], []
    for row in selected.values():
        order = row["baseline"]
        documents = {rid: source["documents"][str(rid)]["text"] for rid in order}
        names = {rid: source["documents"][str(rid)]["name"] for rid in order}
        started = time.perf_counter()
        body = sparse_order(row["text"], order, documents)
        body_ms = 1000 * (time.perf_counter() - started)
        started = time.perf_counter()
        title = sparse_order(row["text"], order, names)
        title_ms = 1000 * (time.perf_counter() - started)
        variants = {"dense_body": [body], "dense_title": [title], "dense_body_title": [body, title]}
        result = {**row, "verified_full": gpu[row["id"]], "body_ms": body_ms, "title_ms": title_ms}
        for name, orders in variants.items():
            started = time.perf_counter()
            result[name] = fuse(order, orders)
            result[name + "_ms"] = (
                1000 * (time.perf_counter() - started)
                + (body_ms if "body" in name else 0)
                + (title_ms if "title" in name else 0)
            )
        elapsed.append(body_ms + title_ms)
        results.append(result)
    output = {
        "metadata": {
            "policy": POLICY,
            "input_sha256": freeze["input_sha256"],
            "incremental_sparse_ms_median": statistics.median(elapsed),
        },
        "results": results,
    }
    write(destination / "polish-output.json.gz", output, compressed=True)
    old = read(STAGE / "development-judgments.json.gz")
    old_by_key = {(row["query_id"], row["recipe_id"]): row for row in old["judgments"]}
    pool = {(row["id"], rid) for row in results for system in SYSTEMS for rid in row[system][:5]}
    missing = sorted(pool - old_by_key.keys())
    calibration = sorted(
        pool & old_by_key.keys(), key=lambda pair: hashlib.sha256(str(pair).encode()).hexdigest()
    )[:8]
    by_query = {row["id"]: row for row in results}
    cards, mapping = [], []
    for qid, rid in [*missing, *calibration]:
        blind = "C" + hashlib.sha256(f"{qid}/{rid}".encode()).hexdigest()[:12]
        cards.append(
            {
                "id": blind,
                "query": by_query[qid]["text"],
                "name": source["documents"][str(rid)]["name"],
                "source": source["documents"][str(rid)]["text"],
            }
        )
        mapping.append(
            {
                "id": blind,
                "query_id": qid,
                "recipe_id": rid,
                "calibration": (qid, rid) in calibration,
            }
        )
    write(
        destination / "polish-audit-cards.json.gz",
        {"cards": sorted(cards, key=lambda c: c["id"])},
        compressed=True,
    )
    write(destination / "polish-audit-mapping.json", {"pairs": mapping})
    print(
        json.dumps(
            {
                "development_groups": len(results),
                "new_pairs": len(missing),
                "calibration_pairs": len(calibration),
                "median_incremental_sparse_ms": statistics.median(elapsed),
            }
        )
    )


def evaluate(output=None):
    from research.stage_aware.evaluate import evaluate as metrics

    freeze = read(HERE / "polish-freeze.json")
    assert sha(HERE / "fusion.py") == freeze["source_sha256"]
    assert sha(HERE / "polish-input.json.gz") == freeze["input_sha256"]
    assert sha(STAGE / "development-corrected-input.json.gz") == freeze["source_input_sha256"]
    assert sha(STAGE / "development-corrected-output.json.gz") == freeze["source_output_sha256"]
    assert (
        sha(BACKEND.parent / "docs/research/retrieval-polish-protocol.md")
        == freeze["protocol_sha256"]
    )
    cards = {row["id"]: row for row in read(HERE / "polish-audit-cards.json.gz")["cards"]}
    observations = {row["id"]: row for row in read(HERE / "polish-source-audit.json")["judgments"]}
    assert set(observations) == set(cards)
    labels = read(STAGE / "development-judgments.json.gz")
    old = {(row["query_id"], row["recipe_id"]): row["grade"] for row in labels["judgments"]}
    calibration = []
    for row in read(HERE / "polish-audit-mapping.json")["pairs"]:
        observation = observations[row["id"]]
        grade = observation["grade"]
        assert type(grade) is int and 0 <= grade <= 3
        assert observation["quote"] in cards[row["id"]]["source"]
        key = (row["query_id"], row["recipe_id"])
        if row["calibration"]:
            calibration.append({"old": old[key], "review": grade})
        else:
            assert key not in old
            labels["judgments"].append({**row, "grade": grade})
    payload = read(HERE / "polish-output.json.gz")
    result = metrics(payload, labels, SYSTEMS, samples=1000)
    result["evidence_class"] = (
        "Consumed development AI labels plus primary source audit; not new human validation"
    )
    result["calibration"] = calibration
    result["policy"] = POLICY
    for name in SYSTEMS:
        result["summary"][name]["useful_query_coverage"] = sum(
            any(g >= 2 for g in row["systems"][name]["grades"]) for row in result["by_group"]
        )
    result["stability"] = {
        name: {
            "top5_unchanged_queries": sum(
                row[name][:5] == row["baseline"][:5] for row in payload["results"]
            ),
            "mean_top5_overlap": statistics.mean(
                len(set(row[name][:5]) & set(row["baseline"][:5])) / 5 for row in payload["results"]
            ),
            "membership_preserved": all(
                len(row[name]) == len(row["baseline"]) and set(row[name]) == set(row["baseline"])
                for row in payload["results"]
            ),
        }
        for name in SYSTEMS[1:]
    }
    write(output or HERE / "polish-metrics.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "evaluate"])
    parser.add_argument("--output-dir", type=Path, help="Fresh folder for preparation artifacts")
    args = parser.parse_args()
    if args.action == "prepare":
        if args.output_dir is None:
            parser.error("prepare requires --output-dir; frozen artifacts cannot be replaced")
        prepare(args.output_dir)
    else:
        if args.output_dir is not None:
            parser.error("--output-dir applies only to prepare")
        print(json.dumps(evaluate()["summary"], indent=2))
