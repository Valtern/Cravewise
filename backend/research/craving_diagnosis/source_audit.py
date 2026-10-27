"""Validate source-state audit provenance; no automatic culinary fact extraction."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from tokenizers import Tokenizer

from research.craving_diagnosis.diagnose import ROOT as RESEARCH
from research.craving_diagnosis.diagnose import read, write

ROOT = Path(__file__).resolve().parent


def analyze():
    cases = read(ROOT / "source-cases.json")
    primary = read(ROOT / "source-review.json")["rows"]
    raw = (ROOT / "agy/source-audit-response.txt").read_text(encoding="utf-8")
    observed = json.loads(raw)["rows"]
    by_id = {c["id"]: c for c in cases}
    if len(observed) != len(by_id) or {r["id"] for r in observed} != set(by_id):
        raise ValueError("Incomplete or duplicate source judgments")
    states = {"supported", "contradicted", "unknown", "underspecified"}
    for row in observed:
        if row["verdict"] not in states:
            raise ValueError("Invalid source evidence state")
        if row["quote"] is not None and row["quote"] not in by_id[row["id"]]["document"]:
            raise ValueError("Quote is not an exact source substring")
    by_observation = {r["id"]: r for r in observed}
    tokenizer = Tokenizer.from_file(str(ROOT.parents[1] / ".semantic-model/tokenizer.json"))
    tokenizer.no_truncation()
    docs = read(RESEARCH / "cpu_distillation/input.json.gz")["documents"]
    visibility = []
    for row in primary:
        if row["expected"] != "supported" or row["quote"] is None:
            continue
        text = docs[str(row["recipe_id"])]["semantic_text"]
        quote = row["quote"]
        at = text.find(quote)
        encoded = tokenizer.encode(text)
        ends = [end for _, end in encoded.offsets[:255] if end]
        visibility.append(
            {
                "id": row["id"],
                "tokens": len(encoded.ids),
                "quote_in_semantic_text": at >= 0,
                "quote_fully_inside_256_token_window": at >= 0 and at + len(quote) <= max(ends),
            }
        )
    disagreements = [
        {"id": r["id"], "primary": r["expected"], "agy": by_observation[r["id"]]["verdict"]}
        for r in primary
        if r["expected"] != by_observation[r["id"]]["verdict"]
    ]
    return {
        "scope": (
            "18 selected claims / 8 public recipes / 2 publishers; "
            "supporting AI agreement, not human gold accuracy"
        ),
        "cases": len(cases),
        "exact_quote_count": sum(r["quote"] is not None for r in observed),
        "primary_counts": dict(Counter(r["expected"] for r in primary)),
        "agy_counts": dict(Counter(r["verdict"] for r in observed)),
        "agreements": len(cases) - len(disagreements),
        "disagreements": disagreements,
        "supported_claim_window_visibility": visibility,
        "source_cases_normalized_lf_sha256": hashlib.sha256(
            (ROOT / "source-cases.json").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    report = analyze()
    write(args.output, report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
