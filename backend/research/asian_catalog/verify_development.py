"""Bounded read-only HTTP verification against the explicit development service."""

import argparse
import collections
import json
import statistics
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BASE = "https://cravewise-api-development.up.railway.app"


def verify(output: Path):
    report = {"verified_at": datetime.now(UTC).isoformat(), "base": BASE, "requests": []}

    def request(payload):
        started = time.perf_counter()
        req = urllib.request.Request(
            BASE + "/api/v1/recommendations",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=45) as response:
            data = json.load(response)
        report["requests"].append(
            {
                "payload": payload,
                "milliseconds": round(1000 * (time.perf_counter() - started), 2),
                "total": data["total_feasible"],
                "status": data["craving_status"],
            }
        )
        return data

    def collect(options):
        rows, revisions, total = [], set(), None
        for offset in range(0, 1000, 100):
            page = request(
                {"budget": None, "recipe_scope": "all", "limit": 100, **options, "offset": offset}
            )
            total = page["total_feasible"]
            rows.extend(page["recommendations"])
            revisions.add(page["catalog_revision"])
            if offset + 100 >= total:
                break
        assert len(rows) == len({r["id"] for r in rows}) == total
        assert len(revisions) == 1
        return rows, page

    with urllib.request.urlopen(BASE + "/health", timeout=30) as response:
        report["health"] = json.load(response)
    assert report["health"]["status"] == "ok"
    plain, first = collect({})
    ranked, last = collect({"craving": "crispy chicken"})
    ids = {r["id"] for r in plain}
    assert len(ids) == 884
    assert ids == {r["id"] for r in ranked}
    assert [r["id"] for r in plain] != [r["id"] for r in ranked]
    assert all(r["craving"] is not None for r in ranked)
    assert last["craving_status"] == "semantic"
    final = request(
        {
            "budget": None,
            "recipe_scope": "all",
            "limit": 5,
            "offset": 880,
            "craving": "crispy chicken",
        }
    )
    assert [r["id"] for r in final["recommendations"]] == [r["id"] for r in ranked[-4:]]
    assert final["catalog_revision"] == last["catalog_revision"]
    meals = request({"budget": None, "limit": 5})
    assert meals["total_feasible"] == 442
    assert all(r["recipe_kind"] in {"main", "breakfast"} for r in meals["recommendations"])
    report["discovery"] = first["discovery"]
    report["reachability"] = {
        "unique": len(ids),
        "visible_pages": 177,
        "final_page_cards": 4,
        "same_eligible_set": True,
        "semantic_order_changed": True,
    }
    sources = collections.Counter(r["attribution"]["source"] for r in plain)
    assert {k: sources[k] for k in ("maff", "hansik", "howtocook")} == {
        "maff": 72,
        "hansik": 63,
        "howtocook": 51,
    }
    assert all(r["attribution"]["license_url"] and r["attribution"]["credit"] for r in plain)
    report["sources"] = dict(sources)
    report["semantic_top5"] = [
        {"name": r["name"], "score": r["craving"]["score"]} for r in ranked[:5]
    ]
    pantry = ["water", "salt", "sugar", "cooking oil", "soy sauce", "garlic", "rice", "egg"]
    report["numeric_coverage"] = []
    for stock in ([], pantry):
        for budget in (50, 100, 200, 300):
            rows, page = collect({"budget": budget, "available_ingredients": stock})
            assert all(
                r["estimated_additional_cost"] is not None
                and float(r["estimated_additional_cost"]) <= budget
                for r in rows
            )
            report["numeric_coverage"].append(
                {
                    "budget": budget,
                    "pantry": bool(stock),
                    "total": len(rows),
                    "new_asian": sum(
                        r["attribution"]["source"] in {"maff", "hansik", "howtocook"} for r in rows
                    ),
                    "excluded": page["discovery"]["excluded"],
                }
            )
    cases = [
        ("vegan", {"restrictions": ["vegan"]}, lambda r: "vegan" in r["tags"]),
        (
            "dairy-peanut",
            {"restrictions": ["dairy", "peanut"]},
            lambda r: not set(r["tags"]) & {"contains-dairy", "contains-peanut"},
        ),
        (
            "exclude-chicken",
            {"excluded_ingredients": ["chicken"]},
            lambda r: (
                "contains-chicken" not in r["tags"]
                and not any(
                    i["name"] == "chicken"
                    for i in r["covered_ingredients"] + r["missing_ingredients"]
                )
            ),
        ),
        (
            "cook-now",
            {"cook_now": True, "available_ingredients": pantry},
            lambda r: not r["missing_ingredients"],
        ),
        (
            "zero-budget",
            {"budget": 0},
            lambda r: (
                r["estimated_additional_cost"] is not None
                and float(r["estimated_additional_cost"]) == 0
            ),
        ),
    ]
    report["hard_constraints"] = []
    for name, options, check in cases:
        before, _ = collect(options)
        after, _ = collect({**options, "craving": "crispy chicken"})
        assert {r["id"] for r in before} == {r["id"] for r in after} <= ids
        assert all(check(r) for r in after), name
        report["hard_constraints"].append(
            {"case": name, "verified": len(after), "same_eligible_set": True}
        )
    durations = [r["milliseconds"] for r in report["requests"]]
    report["timing"] = {
        "request_count": len(durations),
        "median_ms": round(statistics.median(durations), 2),
        "max_ms": max(durations),
        "includes_client_network_and_serialization": True,
        "physical_android_measured": False,
    }
    output.write_text(json.dumps(report, indent=2) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "requests"}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    verify(parser.parse_args().output)
