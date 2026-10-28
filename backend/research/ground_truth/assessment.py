"""Validate local independent reviews and preserve all adjudication disagreements."""

import argparse
import hashlib
import json
from pathlib import Path

from research.craving_diagnosis.diagnose import read, write

STATES = {"supported", "contradicted", "unknown", "underspecified"}
OUTCOMES = {"complete", "useful_partial", "unsuitable", "unresolved"}
ANSWERABILITY = {"answerable", "unsupported", "underspecified", "unresolved"}


def signature(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def complete(intent, card, *, strict=False):
    if intent["state"] == "underspecified" or card is None or card["outcome"] != "complete":
        return False
    essential = [c["id"] for c in intent["conditions"] if c["importance"] == "essential"]
    return bool(essential) and all(
        card["conditions"][key]["state"] == "supported"
        and (not strict or card["conditions"][key]["basis"] == "explicit")
        for key in essential
    )


def validate_review(bundle, review):
    if review.get("bundle_id") != bundle["id"]:
        raise ValueError("Review belongs to a different frozen bundle")
    if review.get("kind") not in {"human_assessment", "human_adjudication"}:
        raise ValueError("Only attested human reviews can enter this path")
    if review.get("human_attested") is not True:
        raise ValueError("Missing human attestation; software cannot prove assessor identity")
    by_id = {c["id"]: c for c in bundle["cases"]}
    if not set(review["queries"]) <= set(by_id):
        raise ValueError("Unknown query")
    for qid, row in review["queries"].items():
        intent = row["intent"]
        if intent.get("locked") is not True:
            raise ValueError("Intent must be locked before recipe exposure")
        if not intent["target"].strip() or not intent["reason"].strip():
            raise ValueError("Intent needs target and reason")
        if intent["state"] not in ANSWERABILITY:
            raise ValueError("Invalid answerability")
        conditions = intent["conditions"]
        ids = [c["id"] for c in conditions]
        if len(set(ids)) != len(ids) or set(ids) != {c["id"] for c in by_id[qid]["conditions"]}:
            raise ValueError("Condition identity changed; draft a new version for added conditions")
        if any(
            c["importance"] not in {"essential", "negotiable"} or not c["claim"].strip()
            for c in conditions
        ) or not any(c["importance"] == "essential" for c in conditions):
            raise ValueError("Invalid essential/negotiable interpretation")
        eligible = set(bundle["queries"][qid]["eligible"])
        for rid, card in row["cards"].items():
            if int(rid) not in eligible or rid not in bundle["documents"]:
                raise ValueError("Ineligible recipe")
            if card["outcome"] not in OUTCOMES or not card["reason"].strip():
                raise ValueError("Invalid satisfaction judgment or missing reason")
            if set(card["conditions"]) != set(ids):
                raise ValueError("Every interpreted condition needs its own evidence state")
            for claim in card["conditions"].values():
                state, basis = claim["state"], claim["basis"]
                if state not in STATES or basis not in {"explicit", "inference", "not_established"}:
                    raise ValueError("Invalid source state/basis")
                quote = claim["quote"]
                if quote and quote not in bundle["documents"][rid]["evidence"]:
                    raise ValueError("Evidence quote is not an exact substring")
                if state in {"supported", "contradicted"} and (
                    not quote or basis == "not_established" or not claim["reason"].strip()
                ):
                    raise ValueError("Source claim needs exact quote and interpretation reason")
                if state in {"unknown", "underspecified"} and basis != "not_established":
                    raise ValueError("Unknown evidence cannot be labeled explicit support")
        if intent["state"] == "unsupported":
            if {int(r) for r in row["cards"]} != eligible:
                raise ValueError("Unsupported requires exhaustive eligible-catalog adjudication")
            essential = {c["id"] for c in conditions if c["importance"] == "essential"}
            if any(
                card["outcome"] == "unresolved"
                or not any(card["conditions"][k]["state"] == "contradicted" for k in essential)
                for card in row["cards"].values()
            ):
                raise ValueError("Unsupported still has unresolved source opportunity")
    return review


def disagreements(bundle, a, b):
    for review in (a, b):
        validate_review(bundle, review)
    if a["role"] != "A" or b["role"] != "B":
        raise ValueError("Need separate A and B exports")
    rows = []
    for case in bundle["cases"]:
        qid = case["id"]
        left, right = a["queries"].get(qid), b["queries"].get(qid)
        if left is None or right is None:
            rows.append({"query_id": qid, "unit": "missing_query", "A": left, "B": right})
            continue
        if left["intent"] != right["intent"]:
            rows.append(
                {"query_id": qid, "unit": "intent", "A": left["intent"], "B": right["intent"]}
            )
        for rid in sorted(set(left["cards"]) | set(right["cards"]), key=int):
            ca, cb = left["cards"].get(rid), right["cards"].get(rid)
            if ca != cb:
                rows.append({"query_id": qid, "unit": "card", "recipe_id": rid, "A": ca, "B": cb})
    return rows


def finalize(bundle, a, b, decision):
    conflicts = disagreements(bundle, a, b)
    if (
        decision.get("kind") != "human_adjudication"
        or decision.get("independent_humans_confirmed") is not True
    ):
        raise ValueError("Adjudicator must attest two independent humans")
    if decision.get("source_reviews") != [signature(a), signature(b)]:
        raise ValueError("Adjudication does not identify these original reviews")
    validate_review(bundle, decision)
    if set(decision["queries"]) != {c["id"] for c in bundle["cases"]}:
        raise ValueError("Adjudication must retain every query, including unresolved")
    for qid, row in decision["queries"].items():
        expected = set(bundle["queries"][qid]["pool"])
        if any(
            qid not in review["queries"]
            or not expected <= {int(r) for r in review["queries"][qid]["cards"]}
            for review in (a, b)
        ):
            raise ValueError("Both humans must assess each pooled card before finalizing")
        expected.update(int(r) for r in a["queries"].get(qid, {}).get("cards", {}))
        expected.update(int(r) for r in b["queries"].get(qid, {}).get("cards", {}))
        if not expected <= {int(r) for r in row["cards"]}:
            raise ValueError("Adjudication cannot drop pooled or independently reviewed cards")
        if not row.get("adjudication_reason", "").strip():
            raise ValueError("Every final query needs an adjudication reason")
    return {**decision, "disagreements": conflicts, "status": "human_adjudicated_pilot"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["compare", "finalize"])
    for name in ["bundle", "a", "b", "output"]:
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--decisions", type=Path)
    args = p.parse_args()
    bundle, a, b = read(args.bundle), read(args.a), read(args.b)
    result = (
        {
            "bundle_id": bundle["id"],
            "source_reviews": [signature(a), signature(b)],
            "disagreements": disagreements(bundle, a, b),
        }
        if args.action == "compare"
        else finalize(bundle, a, b, read(args.decisions))
    )
    write(args.output, result)


if __name__ == "__main__":
    main()
