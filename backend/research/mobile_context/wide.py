"""One source-generated query through the historical 80/20 policy at physical handset precision."""

import argparse
import hashlib
from pathlib import Path

from app.services.craving_plan import expand_candidates
from research.cpu_distillation.data import read, write
from research.mobile_context.trial import HERE, ROOT, load_scores, prompt, sources, wire


def fixture():
    old = read(ROOT / "known_item/final-output.json.gz")
    q = min(
        (r for r in old["results"] if r["applied"]),
        key=lambda r: hashlib.sha256(("context-wide-locked-v1/" + r["id"]).encode()).digest(),
    )
    raw = read(ROOT / "known_item/final-input.json.gz")["documents"]
    evidence = {int(i): v["text"] for i, v in raw.items()}
    names = {int(i): v["name"] for i, v in raw.items()}
    head = expand_candidates(q["text"], q["baseline"], evidence, names)[:80]
    assert head == q["head"]
    return q, head


def compare_step(directory, stage):
    q, head = fixture()
    if stage != "rank":
        rank = load_scores(directory / "rank-wide.jsonl", "rank")
        assert set(rank) == {f"{q['id']}:{i}" for i in head}
        coarse = sorted(head, key=lambda i: -round(rank[f"{q['id']}:{i}"]["score"], 6))
    if stage == "collect":
        verify = load_scores(directory / "verify-wide.jsonl", "verify")
        assert set(verify) == {f"{q['id']}:{i}" for i in coarse[:20]}
        final = (
            sorted(coarse[:20], key=lambda i: -round(verify[f"{q['id']}:{i}"]["score"], 6))
            + coarse[20:]
        )
        result = {
            "query_id": q["id"],
            "request": q["text"],
            "origin": q["recipe_id"],
            "ranked_top20": coarse[:20],
            "verified_top20": final[:20],
            "historical_verified_top20": q["verified_full"][:20],
            "shared_reranked_top20": len(set(coarse[:20]) & set(q["verifier_head"])),
            "coarse_compute_ms": sum(r["ms"] for r in rank.values()),
            "verifier_compute_ms": sum(r["ms"] for r in verify.values()),
        }
        for label, order in [
            ("minilm", q["baseline"]),
            ("reranker", coarse),
            ("combined", final),
            ("original_cuda", q["verified_full"]),
        ]:
            result[label + "_origin_rank"] = (
                order.index(q["recipe_id"]) + 1 if q["recipe_id"] in order else None
            )
        return result
    _, data = sources()
    with (directory / f"{stage}-wide.tsv").open("w", encoding="ascii", newline="\n") as f:
        for rid in head if stage == "rank" else coarse[:20]:
            f.write(
                wire(f"{q['id']}:{rid}", prompt(data, stage, q["text"], data["evidence"][str(rid)]))
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["rank", "verify", "collect"])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = compare_step(args.directory, args.stage)
    if result is not None:
        write(HERE / "full-depth-control.json", result)
