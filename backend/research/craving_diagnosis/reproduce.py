"""Reproduce local research accounting without new labels, training or services."""

import argparse
import gzip
import hashlib
import json

from research.craving_diagnosis.diagnose import analyze, read
from research.craving_diagnosis.probe import ROOT, evaluate
from research.craving_diagnosis.scope import analyze as scopes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models", action="store_true")
    args = p.parse_args()
    manifest = read(ROOT / "artifact-hashes.json")
    for filename, expected in manifest.items():
        raw = (ROOT / filename).read_bytes()
        if not filename.endswith(".gz"):
            raw = raw.replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"Artifact hash mismatch: {filename}")
    if analyze() != read(ROOT / "opportunity.json.gz"):
        raise ValueError("Opportunity reproduction mismatch")
    if scopes() != read(ROOT / "scope-diagnostic.json"):
        raise ValueError("Phase 1 scope reproduction mismatch")
    cases = {r["id"]: r for r in read(ROOT / "source-cases.json")}
    rows = read(ROOT / "agy/source-audit-response.txt")["rows"]
    if len(rows) != len(cases) or {r["id"] for r in rows} != set(cases):
        raise ValueError("Source audit membership mismatch")
    for row in rows:
        if row["quote"] is not None and row["quote"] not in cases[row["id"]]["document"]:
            raise ValueError("Source quote mismatch")
    for name in ["independent", "source-audit"]:
        provenance = read(ROOT / f"agy/{name}-provenance.json")
        for kind, suffix in [("prompt", "brief"), ("response", "response")]:
            path = ROOT / f"agy/{name}-{suffix}.txt"
            if name == "independent" and kind == "response":
                raw = gzip.decompress(path.with_suffix(".txt.gz").read_bytes())
            else:
                raw = path.read_bytes()
            raw = raw.replace(b"\r\n", b"\n")
            if hashlib.sha256(raw).hexdigest() != provenance[f"{kind}_normalized_lf_sha256"]:
                raise ValueError("AGY canonical provenance mismatch")
    if args.models:
        from app.services.semantic import Encoder
        from research.craving_diagnosis.source_audit import analyze as source_audit

        encoder = Encoder(ROOT.parents[1] / ".semantic-model")
        actual = evaluate(encoder, read(ROOT / "probes.json"))
        expected = read(ROOT / "probe-results.json")["rows"]
        for a, b in zip(actual, expected, strict=True):
            for x, y in zip(a.pop("margins"), b.pop("margins"), strict=True):
                if abs(x - y) > 1e-6:
                    raise ValueError("Probe numerical mismatch")
            if a != b:
                raise ValueError("Probe structural mismatch")
        if source_audit() != read(ROOT / "source-audit.json"):
            raise ValueError("Source-state audit mismatch")
    print(
        json.dumps(
            {
                "verified_artifacts": len(manifest),
                "accounting_reproduced": True,
                "models_recomputed": args.models,
                "gpu_used": False,
                "network_used": False,
            }
        )
    )


if __name__ == "__main__":
    main()
