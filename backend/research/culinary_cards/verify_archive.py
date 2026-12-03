"""Verify the released catalog, four retrieval arms and their blind evidence archive."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path

from research.culinary_cards.audit import verify_cards
from research.culinary_cards.compiler import catalog_sources, digest
from research.culinary_cards.run_ablation import read, sha, validate_order


def verify_archive(directory, root, snapshot_path, expected_count):
    if not __debug__:
        raise RuntimeError("Run archive verification with Python assertions enabled")
    for filename, expected in read(directory / "sha256.json").items():
        if sha(root / filename) != expected:
            raise ValueError(f"Archived input changed: {filename}")

    def load(name):
        return read(directory / name)

    manifest = load("manifest.json")
    sources = catalog_sources(read(snapshot_path))
    cards = load("cards.json.gz")["cards"]
    assert len(sources) == len(cards) == expected_count
    assert sha(snapshot_path) == manifest["snapshot_sha256"]
    assert digest([digest(s) for s in sources]) == manifest["ordered_source_sha256"]
    assert sha(directory / "cards.json.gz") == manifest["cards_sha256"]
    verify_cards(sources, cards)
    by_id = {r["recipe_id"]: r for r in sources}

    baseline, cpu, run = (
        load(name) for name in ("baseline.json.gz", "cpu-arms.json.gz", "four-arm-run.json.gz")
    )
    expected_baseline = sha(directory / "baseline.json.gz")
    checkpoint = load("arm3-checkpoint.json.gz")
    assert expected_baseline == checkpoint["signature"]["baseline_sha256"]
    assert expected_baseline == cpu["provenance"]["cpu_arms"]["baseline_sha256"]
    assert run["source_projection"] == baseline["source_projection"] == sources
    assert (
        run["provenance"]["snapshot_sha256_uncompressed"]
        == hashlib.sha256(gzip.decompress(snapshot_path.read_bytes())).hexdigest()
    )
    assert load("ceiling-context.json")["baseline_sha256"] == expected_baseline
    assert load("hybrid.json.gz")["cards_sha256"] == manifest["cards_sha256"]
    assert cpu["provenance"]["cpu_arms"]["hybrid_index_sha256"] == sha(directory / "hybrid.json.gz")
    cohort = gzip.decompress((directory / "cohort-input.json.gz").read_bytes())
    assert hashlib.sha256(cohort).hexdigest() == baseline["provenance"]["cohort_sha256"]
    review = load("review-manifest.json")
    for key, name in (
        ("input", "cpu-arms.json.gz"),
        ("arm3", "arm3-checkpoint.json.gz"),
        ("packet", "review-packet.json.gz"),
        ("map", "review-map.json.gz"),
    ):
        assert review[key + "_sha256"] == sha(directory / name)
    assert review["human_grades"] == 0
    mapping = load("review-map.json.gz")
    packet = {q["id"]: q for q in load("review-packet.json.gz")["queries"]}
    queries = run["results"]
    assert len(queries) == len({q["id"] for q in queries}) == len(json.loads(cohort)["rows"])
    assert set(packet) == set(checkpoint["results"]) == {q["id"] for q in queries}
    seen = set()
    for row, original, local in zip(queries, baseline["results"], cpu["results"], strict=True):
        qid = row["id"]
        assert qid == original["id"] == local["id"]
        eligible = original["eligible"]
        assert row["eligible"] == local["eligible"] == eligible and len(set(eligible)) == len(
            eligible
        )
        assert row["rankings"]["arm0"] == original["rankings"]["arm0"]
        expected_pool = set()
        for arm in ("arm0", "arm1", "arm2", "arm3"):
            ranks = row["rankings"][arm]
            validate_order(eligible, ranks)
            assert ranks == (
                checkpoint["results"][qid]["ranking"] if arm == "arm3" else local["rankings"][arm]
            )
            expected_pool.update(ranks[:5])
        q = packet[qid]
        assert q["text"] == row["text"] and q["constraints"] == row["constraints"]
        members = set()
        for card in q["cards"]:
            cid = card["card_id"]
            assert cid not in seen and mapping[cid]["query_id"] == qid
            seen.add(cid)
            rid = mapping[cid]["recipe_id"]
            members.add(rid)
            assert card["evidence"] == {
                k: v for k, v in by_id[rid].items() if k not in {"recipe_id", "source_key"}
            }
        assert members == expected_pool and len(members) == len(q["cards"])
    assert seen == set(mapping)
    if (directory / "coverage-comparison.json").is_file():
        comparison = load("coverage-comparison.json")
        before = load("coverage-before-888.json.gz")
        assert before["provenance"]["cohort_sha256"] == sha(
            directory / "coverage-before-cohort.json"
        )
        assert all(
            before["provenance"][key] == baseline["provenance"][key]
            for key in ("code_sha256", "minilm_files")
        )
        subset = [q for q in baseline["results"] if "new_dish" in q["slices"]]
        assert len(subset) == 20
        for old, new, pair in zip(before["results"], subset, comparison["rows"], strict=True):
            assert old["text"] == new["text"] == pair["query"]
            assert old["constraints"] == new["constraints"] == pair["constraints"]
            assert pair["target_source_key"] == new["target_source_key"]
            for data, row, point in ((before, old, pair["before"]), (baseline, new, pair["after"])):
                ids = {s["source_key"]: s["recipe_id"] for s in data["source_projection"]}
                target = ids.get(pair["target_source_key"])
                order = row["rankings"]["arm0"]
                assert point["target_present"] == (target is not None)
                assert point["target_eligible"] == (target in row["eligible"])
                assert point["target_rank"] == (
                    order.index(target) + 1 if target in order else None
                )
                assert point["top5"] == [
                    {"recipe_id": rid, "title": data["documents"][str(rid)]["name"]}
                    for rid in order[:5]
                ]
        filtered = load("filtered-cpu-arms.json.gz")
        assert load("grounded-roles.json")["reviewed_cards_sha256"] == sha(
            directory / "grounded-cards.json.gz"
        )
        for old, new in zip(cpu["results"], filtered["results"], strict=True):
            assert (old["id"], old["eligible"], old["rankings"]) == (
                new["id"],
                new["eligible"],
                new["rankings"],
            )
    assert (
        len(load("blind-card-audit-key.json"))
        == manifest["quality_audit"]["blind_review"]["rows"]
        == 50
    )
    return {
        "recipes": len(sources),
        "requests": len(queries),
        "pooled_pairs": len(seen),
        "human_grades": review["human_grades"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            verify_archive(
                args.results.resolve(),
                Path(__file__).resolve().parents[3],
                args.snapshot,
                args.count,
            )
        )
    )
