"""Frozen, CPU-only two-query/two-document discrimination; no serving integration."""

import argparse
import hashlib
import json
from pathlib import Path

from app.services.semantic import MODEL_REVISION, Encoder, query_status

ROOT = Path(__file__).resolve().parent


def evaluate(encoder, cases):
    rows = []
    for case in cases:
        q = encoder.encode(case["queries"])
        d = encoder.encode(case["documents"])
        scores = q @ d.T
        margins = [float(scores[i, i] - scores[i, 1 - i]) for i in range(2)]
        rows.append(
            {
                "id": case["id"],
                "family": case["family"],
                "margins": [round(v, 6) for v in margins],
                "both_directions_correct": all(v > 0 for v in margins),
                "query_status": [query_status(q) or "semantic" for q in case["queries"]],
            }
        )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-directory", type=Path, default=ROOT.parents[1] / ".semantic-model")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    raw = (ROOT / "probes.json").read_bytes().replace(b"\r\n", b"\n")
    rows = evaluate(Encoder(args.model_directory), json.loads(raw))
    report = {
        "kind": "Implementer-authored diagnostic probes, not recipe relevance or human validation",
        "model_revision": MODEL_REVISION,
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "pairs": len(rows),
        "both_correct": sum(r["both_directions_correct"] for r in rows),
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
