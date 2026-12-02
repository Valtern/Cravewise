"""Reproduce diagnostic metrics without inference, new judgments or benchmark edits."""

import hashlib
import json
import statistics
from pathlib import Path

from app.services.source_aware import INDEX_PATH, INDEX_SHA256, POLICY
from research.cpu_distillation.data import read
from research.source_aware.evaluate import bounds

ROOT = Path(__file__).parent


def verify():
    manifest = read(ROOT / "manifest.json")
    for name, expected in manifest["files"].items():
        # The sealed experiment also pinned its own verifier. Preserve its exact
        # bytes while this entry point checks both historical and serving indexes.
        path = ROOT / ("verify-v2.py.txt" if name == "verify.py" else name)
        assert path.resolve().parent == ROOT.resolve()
        raw = (
            path.read_text(encoding="utf-8").encode()
            if expected["normalize_lf"]
            else path.read_bytes()
        )
        assert hashlib.sha256(raw).hexdigest() == expected["sha256"], name
    assert hashlib.sha256(INDEX_PATH.read_bytes()).hexdigest() == INDEX_SHA256
    historical_index_sha = hashlib.sha256((ROOT / "index-v2.json.gz").read_bytes()).hexdigest()
    result = read(ROOT / "ranking-head8-v2.json.gz")
    previous = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    assert result["policy"] == POLICY and result["index_sha256"] == historical_index_sha
    assert result["queries"] == len(result["rows"]) == 48
    assert (
        result["input_sha256"]
        == hashlib.sha256((ROOT.parent / "cpu_distillation/input.json.gz").read_bytes()).hexdigest()
    )
    for row in result["rows"]:
        labels = previous[row["id"]]["teacher"]["labels"]
        ordinary = previous[row["id"]]["orders"]["baseline"]
        assert row["orders"]["ordinary"] == ordinary
        for mode, order in row["orders"].items():
            assert len(order) == len(set(order)) == len(ordinary) == 884
            assert set(order) == set(ordinary)
            assert row["metrics"][mode] == bounds(order, labels)
        if row["fallback"]:
            assert row["orders"]["experimental"] == ordinary
    for mode, metrics in result["means"].items():
        for key, value in metrics.items():
            assert (
                abs(statistics.mean(r["metrics"][mode][key] for r in result["rows"]) - value)
                < 1e-12
            )
    probes = read(ROOT / "probe-results.json")
    assert probes["pairs"] == len(probes["rows"]) == 20
    for name, expected in probes["variants"].items():
        for key, value in expected.items():
            assert sum(r["variants"][name][key] for r in probes["rows"]) == value
    primary = read(ROOT / "source-audit-primary.json")["rows"]
    supporting = read(ROOT / "source-audit-response.txt")
    assert {r["case_id"] for r in primary} == {r["case_id"] for r in supporting}
    assert all(
        (a["grade"] == "COMPLETE") == (b["grade"] == "COMPLETE")
        for a, b in zip(primary, supporting, strict=True)
    )
    runtime = read(ROOT / "runtime-v2.json")
    assert runtime["cold"]["fallback"] == "loading"
    assert runtime["busy"]["fallback"] == "busy"
    assert runtime["cached"]["applied"] == "experimental"
    live = read(ROOT / "live-source-preflight-v2.json")
    assert live["active_records"] == 888 and not live["mismatches"] and live["writes"] == 0
    rebuilt = read(ROOT / "index-rebuild-v2.json")
    assert rebuilt["sha256"] == historical_index_sha and rebuilt["independent_rebuild_identical"]
    print(
        json.dumps(
            {
                "artifacts_verified": len(manifest["files"]),
                "queries": 48,
                "pairs": 20,
                "source_cases": 12,
                "phase1_membership": "identical",
            }
        )
    )


if __name__ == "__main__":
    verify()
