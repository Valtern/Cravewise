"""Check the archived run, source fidelity and original blind audit without inference."""

import gzip
import hashlib
import json
import tempfile
from pathlib import Path

from research.culinary_cards.audit import blind_packet, encoder_lengths, verify_cards
from research.culinary_cards.compiler import catalog_sources, digest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
SNAPSHOT = ROOT / "backend/research/everyday_sources/reviewed-1085-catalog.json.gz"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    data = path.read_bytes()
    return json.loads(gzip.decompress(data) if path.suffix == ".gz" else data)


def main():
    for name, expected in read(HERE / "sha256.json").items():
        assert sha(ROOT / name) == expected, name
    manifest = read(HERE / "manifest.json")
    snapshot = read(SNAPSHOT)
    sources = catalog_sources(snapshot)
    cards = read(HERE / "cards.json.gz")["cards"]
    run = read(HERE / "four-arm-run.json.gz")
    baseline = read(HERE / "baseline.json.gz")
    cohort = gzip.decompress((HERE / "cohort-input.json.gz").read_bytes())
    assert hashlib.sha256(cohort).hexdigest() == baseline["provenance"]["cohort_sha256"]
    assert json.loads(cohort) == read(HERE.parent / "cohort-908.json")
    cpu = read(HERE / "cpu-arms.json.gz")
    checkpoint = read(HERE / "arm3-checkpoint.json.gz")
    hybrid = read(HERE / "hybrid.json.gz")
    review = read(HERE / "review-manifest.json")
    packet = read(HERE / "review-packet.json.gz")
    mapping = read(HERE / "review-map.json.gz")
    assert len(sources) == len(cards) == 1085
    assert sha(SNAPSHOT) == manifest["snapshot_sha256"]
    assert (
        hashlib.sha256(gzip.decompress(SNAPSHOT.read_bytes())).hexdigest()
        == run["provenance"]["snapshot_sha256_uncompressed"]
    )
    assert sha(HERE / "cards.json.gz") == manifest["cards_sha256"]
    assert digest([digest(s) for s in sources]) == manifest["ordered_source_sha256"]
    assert [digest(s) for s in sources] == [c["source_sha256"] for c in cards]
    assert run["source_projection"] == sources == baseline["source_projection"]
    verify_cards(sources, cards)
    assert hybrid["cards_sha256"] == manifest["cards_sha256"]
    assert hybrid["snapshot_sha256"] == run["provenance"]["snapshot_sha256_uncompressed"]
    assert sha(HERE / "hybrid.json.gz") == run["provenance"]["cpu_arms"]["hybrid_index_sha256"]
    assert sha(HERE / "baseline.json.gz") == checkpoint["signature"]["baseline_sha256"]
    assert sha(HERE / "baseline.json.gz") == run["provenance"]["cpu_arms"]["baseline_sha256"]
    for name, file in (
        ("input", "cpu-arms.json.gz"),
        ("arm3", "arm3-checkpoint.json.gz"),
        ("packet", "review-packet.json.gz"),
        ("map", "review-map.json.gz"),
    ):
        assert sha(HERE / file) == review[name + "_sha256"]
    assert review["human_grades"] == 0
    assert read(HERE / "ceiling-context.json")["baseline_sha256"] == sha(HERE / "baseline.json.gz")
    rows = run["results"]
    assert len(rows) == len(baseline["results"]) == len(cpu["results"]) == 124
    assert len({r["id"] for r in rows}) == 124
    queries = {q["id"]: q for q in packet["queries"]}
    assert len(queries) == 124 and len(mapping) == 1303
    seen = set()
    for row, old, cpu_row in zip(rows, baseline["results"], cpu["results"], strict=True):
        assert row["id"] == old["id"] == cpu_row["id"]
        eligible = row["eligible"]
        assert eligible == old["eligible"] == cpu_row["eligible"] and len(eligible) == len(
            set(eligible)
        )
        assert row["rankings"]["arm0"] == old["rankings"]["arm0"]
        for arm in ("arm0", "arm1", "arm2", "arm3"):
            order = row["rankings"][arm]
            assert len(order) == len(eligible) and set(order) == set(eligible), (row["id"], arm)
            if arm != "arm3":
                assert order == cpu_row["rankings"][arm]
        saved = checkpoint["results"][row["id"]]
        assert (
            row["rankings"]["arm3"] == saved["ranking"] and row["arm3_applied"] == saved["applied"]
        )
        q = queries[row["id"]]
        assert q["text"] == row["text"] and q["constraints"] == row["constraints"]
        expected = {
            rid for arm in ("arm0", "arm1", "arm2", "arm3") for rid in row["rankings"][arm][:5]
        }
        actual = set()
        for card in q["cards"]:
            cid = card["card_id"]
            assert cid not in seen and mapping[cid]["query_id"] == row["id"]
            seen.add(cid)
            rid = mapping[cid]["recipe_id"]
            actual.add(rid)
            source = next(s for s in sources if s["recipe_id"] == rid)
            assert card["evidence"] == {
                k: v for k, v in source.items() if k not in {"recipe_id", "source_key"}
            }
        assert actual == expected and len(actual) == len(q["cards"])
    assert seen == set(mapping)
    lengths = encoder_lengths(
        snapshot, sources, cards, ROOT / "backend/.semantic-model/tokenizer.json"
    )
    for name, values in lengths.items():
        assert manifest["quality_audit"]["encoder_truncation"][name] == {
            "max_tokens": max(values),
            "would_truncate": sum(n > 256 for n in values),
        }
    with tempfile.TemporaryDirectory() as directory:
        result = blind_packet(Path(directory), sources, cards, lengths["baseline"])
        assert (Path(directory) / "blind-card-audit.md").read_text(encoding="utf-8") == (
            HERE / "blind-card-audit.md"
        ).read_text(encoding="utf-8")
        assert read(Path(directory) / "blind-card-audit-key.json") == read(
            HERE / "blind-card-audit-key.json"
        )
    assert result == manifest["quality_audit"]["blind_review"]
    assert result["rows"] == 50 and result["baseline_truncated_rows"] == 21
    print(
        json.dumps(
            {
                "source_cards_verified": len(cards),
                "requests_all_four_membership_verified": len(rows),
                "pooled_pairs_verified": len(seen),
                "audit_rows_reproduced": result["rows"],
                "publishers": result["publishers"],
                "arm2_applied": sum(
                    r["arm2_action"]["experimental_status"] == "applied" for r in rows
                ),
                "arm3_applied": sum(r["arm3_applied"] for r in rows),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
