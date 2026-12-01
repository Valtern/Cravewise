"""Compare complete request orders from a new serving replay with the frozen records."""

import argparse
import hashlib
import json
from pathlib import Path

from research.cpu_distillation.data import read
from research.source_aware.evaluate import bounds

ROOT = Path(__file__).parent


def compare(current, archived, historical):
    assert current["snapshot_sha256"] == archived["snapshot_sha256"]
    if historical:
        assert len(current["eligible"]) == archived["eligible"]
    else:
        assert current["eligible"] == archived["eligible"]
    previous = {x["id"]: x for x in archived["rows"]}
    assert len(previous) == len(current["rows"]) and set(previous) == {
        x["id"] for x in current["rows"]
    }
    result = {}
    for mode in ("ordinary", "experimental"):
        changes, first_page_changes, fallbacks, orders = [], [], [], []
        for row in current["rows"]:
            old = previous[row["id"]]
            before = (
                old["orders"]["current" if mode == "experimental" else mode]
                if historical
                else old[mode]["order"]
            )
            after = row[mode]["order"]
            assert len(after) == len(current["eligible"]) and set(after) == set(current["eligible"])
            assert len(before) == len(after) and set(before) == set(after)
            orders.append([row["id"], after])
            if before != after:
                changes.append(row["id"])
            if before[:5] != after[:5]:
                first_page_changes.append(row["id"])
            if row[mode]["fallback"]:
                fallbacks.append([row["id"], row[mode]["fallback"]])
        result[mode] = {
            "changed_orders": changes,
            "changed_first_pages": first_page_changes,
            "fallbacks": fallbacks,
            "order_sha256": hashlib.sha256(
                json.dumps(orders, separators=(",", ":")).encode()
            ).hexdigest(),
        }
    if historical:
        teachers = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
        for mode in result:
            metrics = [
                bounds(row[mode]["order"], teachers[row["id"]]["teacher"]["labels"])
                for row in current["rows"]
                if previous[row["id"]]["kind"] == "consumed"
            ]
            assert len(metrics) == 48
            result[mode]["consumed_qwen_counts"] = {
                key: sum(m[key] for m in metrics)
                for key in (
                    "useful_request_lower",
                    "useful_request_upper",
                    "complete_request_lower",
                    "complete_request_upper",
                    "unjudged_top5",
                )
            }
    return {"cases": len(previous), "eligible": len(current["eligible"]), "modes": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fresh", type=Path)
    parser.add_argument("historical", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "fresh": compare(read(args.fresh), read(ROOT / "rankings.json.gz"), False),
                "historical": compare(
                    read(args.historical), read(ROOT.parent / "dish_stage/results.json.gz"), True
                ),
            },
            indent=2,
            sort_keys=True,
        )
    )
