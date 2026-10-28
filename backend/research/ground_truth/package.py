"""Generate portable, offline blinded reviewer pages; no hosted collection."""

import argparse
import json
from pathlib import Path

from research.craving_diagnosis.diagnose import read
from research.ground_truth.assessment import disagreements, signature
from research.ground_truth.build import ROOT, digest


def payload(bundle, role, a=None, b=None):
    queries = []
    for case in sorted(bundle["cases"], key=lambda c: digest(f"{role}:{c['id']}")):
        pool = bundle["queries"][case["id"]]
        queries.append(
            {
                **{key: case[key] for key in ["id", "text", "conditions", "scope"]},
                "pool": sorted(pool["pool"], key=lambda r: digest(f"{role}:{case['id']}:{r}")),
                "eligible": pool["eligible"],
            }
        )
    result = {
        "bundle_id": bundle["id"],
        "role": role,
        "cases": queries,
        "documents": bundle["documents"],
    }
    if role == "adjudicator":
        result.update(
            A=a,
            B=b,
            source_reviews=[signature(a), signature(b)],
            disputes=disagreements(bundle, a, b),
        )
    return result


def render(bundle, role, output, a=None, b=None, *, qa=False):
    content = payload(bundle, role, a, b)
    content["qa"] = qa
    data = json.dumps(content, ensure_ascii=False).replace("<", "\\u003c")
    html = (ROOT / "review.html").read_text(encoding="utf-8").replace("/*PAYLOAD*/null", data)
    output.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, default=ROOT / "bundle.json.gz")
    parser.add_argument("--role", choices=["A", "B", "adjudicator"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--a", type=Path)
    parser.add_argument("--b", type=Path)
    parser.add_argument(
        "--qa", action="store_true", help="Synthetic UI rehearsal, rejected by human scoring"
    )
    args = parser.parse_args()
    render(
        read(args.bundle),
        args.role,
        args.output,
        read(args.a) if args.a else None,
        read(args.b) if args.b else None,
        qa=args.qa,
    )
