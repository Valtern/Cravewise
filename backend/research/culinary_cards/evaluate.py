"""Blind pooled top-five cards and evaluate paired, explicitly judged rankings."""

import argparse
import gzip
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

ARMS = ("arm0", "arm1", "arm2", "arm3")
METRICS = ("complete_at_5", "useful_at_1")
PROTOCOL = Path(__file__).with_name("evaluation-protocol.md")


def freeze(run, documents, protocol):
    return {
        name: hashlib.sha256(data).hexdigest()
        for name, data in (("run", run), ("documents", documents), ("protocol", protocol))
    }


def verify_freeze(manifest, run, documents, protocol):
    if manifest != freeze(run, documents, protocol):
        raise ValueError("Frozen evaluation inputs changed")


def cached_ceiling(query, documents, raw_input, output, *, selection_hash, source_hashes):
    """Reuse a verified archived result only when every model input matches."""
    metadata = output["metadata"]
    if (
        metadata["input_sha256"] != hashlib.sha256(raw_input).hexdigest()
        or metadata["selection_sha256"] != selection_hash
        or metadata["source_hashes"] != source_hashes
    ):
        raise ValueError("Cached model provenance does not match")
    old_input = json.loads(
        gzip.decompress(raw_input) if raw_input[:2] == b"\x1f\x8b" else raw_input
    )
    old_queries = [r for r in old_input["queries"] if r["id"] == query["id"]]
    old_results = [r for r in output["results"] if r["id"] == query["id"]]
    keys = ("id", "text", "baseline", "serving_guard")
    if (
        len(old_queries) != 1
        or len(old_results) != 1
        or query["serving_guard"] is not None
        or not old_results[0]["applied"]
        or any(
            old_queries[0][key] != query[key] or old_results[0][key] != query[key] for key in keys
        )
    ):
        raise ValueError("Cached query or baseline does not match")
    for rid in query["baseline"]:
        old = old_input["documents"].get(str(rid), {})
        new = documents.get(str(rid), {})
        if any(not old.get(key) or old.get(key) != new.get(key) for key in ("name", "text")):
            raise ValueError("Cached source evidence does not match")
    ranking = old_results[0]["verified_full"]
    if len(ranking) != len(query["baseline"]) or set(ranking) != set(query["baseline"]):
        raise ValueError("Cached eligible membership does not match")
    return ranking


def control_rankings(query, eligible, raw_vectors, abstracts, encoder, *, guarded=False):
    """Use the released raw index and the same encoder for card abstracts."""
    import numpy as np

    if any(rid not in raw_vectors or rid not in abstracts for rid in eligible):
        raise ValueError("Control representation missing for eligible recipe")
    if guarded or not eligible:
        return {"arm0": list(eligible), "arm1": list(eligible)}
    texts = sorted({abstracts[rid] for rid in eligible})
    vectors = {}
    for start in range(0, len(texts), 8):
        batch = texts[start : start + 8]
        vectors.update(zip(batch, encoder.encode(batch), strict=True))
    query_vector = encoder.encode([query])[0]
    result = {}
    for arm, rows in (
        ("arm0", [raw_vectors[rid] for rid in eligible]),
        ("arm1", [vectors[abstracts[rid]] for rid in eligible]),
    ):
        scores = np.asarray(rows, dtype=np.float32) @ query_vector
        if not np.isfinite(scores).all():
            raise ValueError("Invalid control scores")
        result[arm] = [
            rid
            for _, rid in sorted(
                zip(scores, eligible, strict=True), key=lambda item: -round(float(item[0]), 6)
            )
        ]
    return result


def validate(run):
    seen = set()
    for row in run["results"]:
        if row["id"] in seen or not row["cluster"]:
            raise ValueError("Duplicate query or missing independent cluster")
        seen.add(row["id"])
        if row["answerability"] not in ("answerable", "unanswerable", "unknown"):
            raise ValueError("Invalid answerability")
        eligible = row["eligible"]
        if len(eligible) != len(set(eligible)):
            raise ValueError("Duplicate eligible recipe")
        if set(row["rankings"]) != set(ARMS):
            raise ValueError("All four arms are required")
        for ranking in row["rankings"].values():
            if len(ranking) != len(eligible) or set(ranking) != set(eligible):
                raise ValueError("Ranking changed eligible membership")
    if not seen:
        raise ValueError("No queries")


def make_packet(run, documents, *, seed=None):
    validate(run)
    rng = random.SystemRandom() if seed is None else random.Random(seed)
    queries, mapping = [], {}
    for row in run["results"]:
        pool = sorted({rid for ranking in row["rankings"].values() for rid in ranking[:5]})
        rng.shuffle(pool)
        cards = []
        for rid in pool:
            # A random identifier also hides the source ID and the original position.
            card_id = f"{rng.getrandbits(128):032x}"
            if card_id in mapping:
                raise ValueError("Duplicate blinded ID")
            doc = documents[str(rid)]
            mapping[card_id] = {"query_id": row["id"], "recipe_id": rid}
            cards.append({"card_id": card_id, "name": doc["name"], "evidence": doc["evidence"]})
        queries.append(
            {
                "id": row["id"],
                "text": row["text"],
                "constraints": row["constraints"],
                "cards": cards,
            }
        )
    return {"queries": queries}, mapping


def evaluate(run, labels, *, samples=5000, seed=20261202):
    validate(run)
    if samples < 1:
        raise ValueError("At least one bootstrap sample required")
    grades = {}
    eligible_by_query = {row["id"]: set(row["eligible"]) for row in run["results"]}
    for label in labels["judgments"]:
        key = (label["query_id"], label["recipe_id"])
        grade = label["grade"]
        if key in grades or type(grade) is not int or grade not in (0, 1, 2):
            raise ValueError("Duplicate, unresolved or invalid judgment")
        if key[1] not in eligible_by_query.get(key[0], set()):
            raise ValueError("Judgment lies outside the frozen query and eligible scope")
        grades[key] = grade
    decisions = {}
    for decision in labels.get("answerability_reviews", []):
        qid = decision["query_id"]
        if qid in decisions or qid not in eligible_by_query:
            raise ValueError("Duplicate or unknown scope review")
        value = decision["answerability"]
        if value not in {"answerable", "unanswerable", "unknown"}:
            raise ValueError("Invalid scope review")
        decisions[qid] = value
    for row in run["results"]:
        qid = row["id"]
        value = decisions.get(qid, row["answerability"])
        eligible = eligible_by_query[qid]
        if value == "answerable":
            if not any(grades.get((qid, rid)) == 2 for rid in eligible):
                raise ValueError("Answerable needs a reviewed complete match in the eligible set")
        elif value == "unanswerable":
            if any(grades.get((qid, rid)) not in {0, 1} for rid in eligible):
                raise ValueError("Unanswerable needs a fully judged eligible set without a match")
    per_query = []
    for row in run["results"]:
        pool = {rid for ranking in row["rankings"].values() for rid in ranking[:5]}
        if any((row["id"], rid) not in grades for rid in pool):
            raise ValueError(f"Unjudged top-five pool for {row['id']}")
        metrics = {}
        for arm, ranking in row["rankings"].items():
            values = [grades[row["id"], rid] for rid in ranking[:5]]
            metrics[arm] = {
                "complete_at_5": int(2 in values),
                "useful_at_1": int(bool(values) and values[0] >= 1),
            }
        per_query.append(
            {
                "cluster": row["cluster"],
                "answerability": decisions.get(row["id"], row["answerability"]),
                "slices": row["slices"],
                "metrics": metrics,
            }
        )

    selected = [row for row in per_query if row["answerability"] == "answerable"]

    def averages(rows):
        if not rows:
            return None
        return {
            arm: {
                metric: sum(r["metrics"][arm][metric] for r in rows) / len(rows)
                for metric in METRICS
            }
            for arm in ARMS
        }

    clusters = sorted({r["cluster"] for r in selected})
    grouped = {cluster: [r for r in selected if r["cluster"] == cluster] for cluster in clusters}
    rng = random.Random(seed)
    draws = [[rng.choice(clusters) for _ in clusters] for _ in range(samples)] if clusters else []
    differences = {}
    if selected:
        for arm in ARMS[1:]:
            differences[arm] = {}
            for metric in METRICS:

                def delta(rows, arm=arm, metric=metric):
                    return sum(
                        r["metrics"][arm][metric] - r["metrics"]["arm0"][metric] for r in rows
                    ) / len(rows)

                bootstrap = sorted(
                    delta([row for cluster in draw for row in grouped[cluster]]) for draw in draws
                )
                differences[arm][metric] = {
                    "mean": delta(selected),
                    "bootstrap_95": [
                        bootstrap[int((samples - 1) * 0.025)],
                        bootstrap[int((samples - 1) * 0.975)],
                    ],
                }
    counts = Counter(r["answerability"] for r in per_query)
    slices = sorted({name for r in per_query for name in r["slices"]})
    primary = averages(selected)
    slice_means = {name: averages([r for r in selected if name in r["slices"]]) for name in slices}
    # Report numerical comparisons separately. A development or AI-labeled cohort
    # can produce these numbers and cannot establish the human promotion gate.
    criteria = {}
    for metric, minimum in (("complete_at_5", 0.15), ("useful_at_1", 0.10)):
        difference = differences.get("arm2", {}).get(metric)
        criteria[metric] = {
            "minimum_gain": minimum,
            "gain_met": difference["mean"] >= minimum if difference else None,
            "paired_ci_above_zero": (
                difference["bootstrap_95"][0] > 0 if difference and len(clusters) > 1 else None
            ),
        }
    for name in ("en", "constrained"):
        subset = slice_means.get(name)
        criteria[f"{name}_no_net_loss"] = (
            all(subset["arm2"][metric] >= subset["arm0"][metric] for metric in METRICS)
            if subset
            else None
        )
    ceiling = primary["arm3"]["complete_at_5"] if primary else 0
    ratio = primary["arm2"]["complete_at_5"] / ceiling if ceiling else None
    criteria["gpu_ceiling_share"] = ratio
    criteria["gpu_ceiling_85_percent_met"] = ratio >= 0.85 if ratio is not None else None
    return {
        "evidence_class": labels.get("evidence_class", "unspecified"),
        "answerability": {key: counts[key] for key in ("answerable", "unanswerable", "unknown")},
        "primary": primary,
        "numerical_criteria": criteria,
        "differences": differences,
        "slices": slice_means,
        "slice_counts": {name: sum(name in r["slices"] for r in selected) for name in slices},
        "bootstrap": {
            "unit": "cluster",
            "clusters": len(clusters),
            "samples": samples,
            "seed": seed,
        },
        "gate": "not assessed: independent review, faithfulness, safety and operations required",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "packet", "evaluate"))
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument(
        "--input", required=True, type=Path, help="source documents or adjudicated judgments"
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--mapping", type=Path, help="private mapping, required for packet")
    parser.add_argument("--freeze", type=Path, help="frozen input manifest, required for packet")
    parser.add_argument("--seed", type=int, default=20261202)
    args = parser.parse_args()
    raw_run, raw_input = args.run.read_bytes(), args.input.read_bytes()
    run, payload = (
        json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)
        for raw in (raw_run, raw_input)
    )
    if args.action == "freeze":
        validate(run)
        result = freeze(raw_run, raw_input, PROTOCOL.read_bytes())
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
        return
    if args.action == "packet":
        if not args.mapping or args.mapping.resolve() == args.output.resolve():
            parser.error("packet requires a separate --mapping")
        if not args.freeze:
            parser.error("packet requires a frozen input manifest")
        verify_freeze(
            json.loads(args.freeze.read_bytes()), raw_run, raw_input, PROTOCOL.read_bytes()
        )
        if args.output.exists() or args.mapping.exists():
            parser.error("packet and mapping paths must not already exist")
        result, mapping = make_packet(run, payload)
        with args.mapping.open("x", encoding="utf-8") as handle:
            json.dump(mapping, handle, ensure_ascii=False, indent=2)
    else:
        result = evaluate(run, payload, seed=args.seed)
        result["input_sha256"] = {
            "run": hashlib.sha256(raw_run).hexdigest(),
            "judgments": hashlib.sha256(raw_input).hexdigest(),
        }
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
