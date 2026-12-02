"""Convert the completed local craving intake to the four-arm runner's input."""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from app.schemas.constraints import MealSearchConstraints

SLOTS = {"english_everyday": 60, "cjk_mixed": 20, "constrained": 20}
RUNNER_FIELDS = {"craving", "limit", "offset", "search_mode"}


def freeze_intake(raw, development_texts):
    rows = []
    slots, identifiers, requests = set(), set(), set()
    allocations = Counter()
    for line_number, row in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))), 2):
        try:
            slot, group = row["slot_id"].strip(), row["cohort_slot"].strip()
            qid, cluster = row["query_id"].strip(), row["cluster_id"].strip()
            text = row["craving_text"].strip()
            if not all(
                (
                    slot,
                    qid,
                    cluster,
                    text,
                    row["language"].strip(),
                    row["independent_origin"].strip(),
                )
            ):
                raise ValueError("Incomplete intake record")
            if slot in slots or qid in identifiers or group not in SLOTS:
                raise ValueError("Duplicate identifier or unrecognized collection slot")
            if row["reuse_authorized"].strip().lower() not in {"yes", "true"}:
                raise ValueError("Missing affirmative reuse decision")
            normalized = " ".join(text.casefold().split())
            if normalized in development_texts:
                raise ValueError("Request matches the frozen development set")
            constraints = json.loads(row["constraints_json"])
            if not isinstance(constraints, dict) or constraints.keys() & RUNNER_FIELDS:
                raise ValueError("Use only Phase 1 constraints")
            parsed = MealSearchConstraints.model_validate({**constraints, "craving": text})
            canonical = parsed.model_dump(mode="json", exclude=RUNNER_FIELDS)
            signature = (normalized, json.dumps(canonical, sort_keys=True))
            if signature in requests:
                raise ValueError("Duplicate craving with the same constraints")
            slices = {s.strip() for s in row["slices"].split(";") if s.strip()}
            if group == "cjk_mixed" and "cjk" in slices:
                slices.add("cjk_mixed")
            expected = {
                "english_everyday": "en",
                "constrained": "constrained",
                "cjk_mixed": "cjk_mixed",
            }[group]
            if expected not in slices:
                raise ValueError("Predeclared slice missing for collection slot")
            if group == "constrained" and not (
                parsed.recipe_scope != "all"
                or parsed.budget is not None
                or parsed.cook_now
                or parsed.available_ingredients
                or parsed.excluded_ingredients
                or parsed.restrictions
            ):
                raise ValueError("Constrained slot contains no Phase 1 constraint")
            slots.add(slot)
            identifiers.add(qid)
            requests.add(signature)
            allocations[group] += 1
            rows.append(
                {
                    "id": qid,
                    "cluster": cluster,
                    "text": text,
                    "constraints": canonical,
                    "slices": sorted(slices),
                    "language": row["language"].strip(),
                }
            )
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise ValueError(
                f"Invalid intake on CSV line {line_number}: {type(exc).__name__}"
            ) from exc
    if allocations != SLOTS:
        raise ValueError(f"Need the frozen slot allocation {SLOTS}; received {dict(allocations)}")
    return {
        "evidence_class": "coordinator-attested independent requests; human judgments pending",
        "intake_sha256": hashlib.sha256(raw).hexdigest(),
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    dev_file = Path(__file__).parents[1] / "culinary_cards" / "cohort-908.json"
    development = {
        " ".join(r["text"].casefold().split()) for r in json.loads(dev_file.read_bytes())["rows"]
    }
    try:
        result = freeze_intake(args.intake.read_bytes(), development)
    except ValueError as exc:
        parser.error(str(exc))
    with args.output.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        file.write("\n")
