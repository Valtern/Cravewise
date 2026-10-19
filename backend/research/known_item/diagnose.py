"""Prepare small primary-AI audits and descriptive lexical checks, without relabeling recall."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from research.known_item.dataset import SEED, digest, normalized
from research.semantic_upgrade.experiment import write
from research.semantic_upgrade.metrics import read


def longest_copy(query, document):
    words, source = normalized(query).split(), normalized(document).split()
    phrases = " " + " ".join(source) + " "
    for size in range(len(words), 0, -1):
        if any(
            " " + " ".join(words[start : start + size]) + " " in phrases
            for start in range(len(words) - size + 1)
        ):
            return size
    return 0


def validity(input_path, output):
    payload = read(input_path)
    by_recipe = defaultdict(list)
    for q in payload["queries"]:
        by_recipe[q["recipe_id"]].append(q)
    chosen = sorted(by_recipe, key=lambda rid: digest(f"{SEED}:audit:{rid}"))[:12]
    cases = [
        {"recipe_id": rid, "queries": by_recipe[rid], "document": payload["documents"][str(rid)]}
        for rid in chosen
    ]
    for case in cases:
        for query in case["queries"]:
            query.pop("baseline")
    write(
        output,
        {
            "selection": "First twelve recipe hashes in the frozen audit namespace; no ranks",
            "cases": cases,
        },
        compressed=True,
    )


def lexical(input_path, output):
    payload = read(input_path)
    summary, rows = {}, []
    for q in payload["queries"]:
        doc = payload["documents"][str(q["recipe_id"])]["text"]
        # Exclude the title line when detecting instruction-like copying.
        body = doc.split("\n", 1)[-1]
        rows.append(
            {
                "id": q["id"],
                "kind": q["kind"],
                "words": len(q["text"].split()),
                "conditions": len(q["conditions"]),
                "max_body_copy_words": longest_copy(q["text"], body),
            }
        )
    for kind in ["vague", "complex"]:
        part = [r for r in rows if r["kind"] == kind]
        summary[kind] = {
            "queries": len(part),
            "mean_words": sum(r["words"] for r in part) / len(part),
            "condition_counts": dict(Counter(r["conditions"] for r in part)),
            "six_word_copy_flags": sum(r["max_body_copy_words"] >= 6 for r in part),
        }
    write(output, {"summary": summary, "per_query": rows}, compressed=True)


def alternatives(input_path, ranking_path, cases_path, mapping_path):
    payload, ranked = read(input_path), read(ranking_path)
    chosen = []
    for kind in ["vague", "complex"]:
        misses = [
            q
            for q in ranked["results"]
            if q["kind"] == kind
            and any(q[s].index(q["recipe_id"]) >= 5 for s in ["baseline", "verified_full"])
        ]
        chosen.extend(sorted(misses, key=lambda q: digest(f"{SEED}:alternative:{q['id']}"))[:6])
    cases, mapping = [], {}
    for q in chosen:
        ids = {q["recipe_id"], q["baseline"][0], q["verified_full"][0]}
        for rid in sorted(ids, key=lambda rid: digest(f"{SEED}:{q['id']}:{rid}")):
            key = digest(f"{SEED}:blind:{q['id']}:{rid}")[:16]
            cases.append(
                {"id": key, "query": q["text"], "document": payload["documents"][str(rid)]}
            )
            mapping[key] = {
                "query_id": q["id"],
                "recipe_id": rid,
                "origin": rid == q["recipe_id"],
                "baseline_top1": rid == q["baseline"][0],
                "gpu_top1": rid == q["verified_full"][0],
            }
    cases.sort(key=lambda c: digest(c["id"]))
    write(
        cases_path,
        {
            "selection": (
                "Six hash-selected misses per kind; origin and both top-one recipes, "
                "system/rank/origin hidden"
            ),
            "cases": cases,
        },
        compressed=True,
    )
    write(mapping_path, mapping, compressed=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["validity", "lexical", "alternatives"])
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rankings", type=Path)
    parser.add_argument("--mapping", type=Path)
    args = parser.parse_args()
    if args.action == "alternatives":
        alternatives(args.input, args.rankings, args.output, args.mapping)
    else:
        {"validity": validity, "lexical": lexical}[args.action](args.input, args.output)
