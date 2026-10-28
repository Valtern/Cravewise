"""Check the frozen assessment package; optional CPU-only ranking recomputation."""

import argparse
import hashlib
import json

from research.craving_diagnosis.diagnose import read
from research.ground_truth.build import ROOT, digest, freeze, inventory
from research.ground_truth.package import payload


def verify(*, models=False):
    hashes = read(ROOT / "artifact-hashes.json")
    for name, expected in hashes.items():
        raw = (ROOT / name).read_bytes()
        if not name.endswith(".gz"):
            raw = raw.replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Frozen artifact changed: " + name)
    bundle = read(ROOT / "bundle.json.gz")
    body = {k: v for k, v in bundle.items() if k != "id"}
    assert digest(json.dumps(body, sort_keys=True, ensure_ascii=False)) == bundle["id"]
    assert bundle["cases"] == read(ROOT / "cases.json")["cases"]
    assert inventory(bundle) == read(ROOT / "inventory.json")
    assert {qid: q["baseline"] for qid, q in bundle["queries"].items()} == read(
        ROOT / "baseline-run.json"
    )
    a, b = payload(bundle, "A"), payload(bundle, "B")
    assert [c["id"] for c in a["cases"]] != [c["id"] for c in b["cases"]]
    for case in bundle["cases"]:
        query = bundle["queries"][case["id"]]
        assert set(query["baseline"]["shown"]) <= set(query["pool"]) <= set(query["eligible"])
        assert all(set(r) == set(query["eligible"]) for r in query["rankings"].values())
        assert all(len(r) == len(set(r)) for r in query["rankings"].values())
        if case["exhaustive_review"]:
            assert set(query["pool"]) == set(query["eligible"])
    audit = read(ROOT / "exploratory-audit.json")
    cases = {c["id"]: c for c in audit["cases"]}
    assert len(audit["provider_rows"]) == len(cases) == 12
    for row in audit["provider_rows"]:
        assert row["quote"] is None or row["quote"] in cases[row["id"]]["document"]
    if models:
        assert freeze() == bundle, "CPU/Phase 1 reproduction differs from frozen bundle"
    return {"artifacts": len(hashes), "cpu_recomputed": models, "human_judgments": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", action="store_true")
    print(json.dumps(verify(models=parser.parse_args().models)))
