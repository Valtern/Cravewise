"""Offline Phase 1 comparison. Run from backend: python -m research.phase1.run."""

import argparse
import json
from datetime import datetime
from fractions import Fraction
from unittest.mock import patch

from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates
from research.phase1.oracle import Oracle, digest, safety
from research.phase1.snapshot import ROOT, candidates, load


def money(value):
    if value is None:
        return None
    assert value.is_finite() and value >= 0 and value == value.to_integral_value()
    return int(value)


def actual(catalog, scenario):
    inputs = {k: v for k, v in scenario.items() if k not in {"id", "group", "pantry_level"}}
    if "cook_now" not in MealSearchConstraints.model_fields and inputs.get("cook_now") is False:
        inputs.pop("cook_now")  # Original implementation baseline, before the additive field.
    rows, revision, total = [], None, None
    for offset in range(0, len(catalog) + 100, 100):
        response = recommend_from_candidates(
            catalog, MealSearchConstraints(**inputs, limit=100, offset=offset)
        )
        assert revision is None or revision == response.catalog_revision
        assert total is None or total == response.total_feasible
        revision, total = response.catalog_revision, response.total_feasible
        rows += [
            {
                "id": r.id,
                "name": r.name,
                "cost": money(r.estimated_additional_cost),
                "covered": len(r.covered_ingredients),
                "required": len(r.covered_ingredients) + len(r.missing_ingredients),
                "lines": {i.name: money(i.estimated_cost) for i in r.missing_ingredients},
            }
            for r in response.recommendations
        ]
        if len(rows) >= total:
            break
    assert len(rows) == total and len({r["id"] for r in rows}) == total
    return rows


def evaluate(*, baseline=False):
    data, snapshot_hash = load()
    assert snapshot_hash == "022232be8421b3ad19ae1d2d3ba91316bad0bab02b6c4ab2450d0d4c0025155e", (
        "Changed snapshot requires a new versioned experiment"
    )
    dataset = json.loads((ROOT / "scenarios.json").read_text(encoding="utf-8"))
    assert digest(dataset) == "6c7d83ef530bff37723c37eab1c0e2eeacb815e213c126a2e8e9b9b383e8b356", (
        "Changed scenarios require a new versioned experiment"
    )
    scenarios = [s for s in dataset["cases"] if not baseline or s["group"] == "core"]
    catalog, oracle = candidates(data), Oracle(data)
    capture = datetime.fromisoformat(data["captured_at"])

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return capture.astimezone(tz) if tz else capture.replace(tzinfo=None)

    outputs, expectations, ablations, unique_ids = [], {}, [], set()
    recipe_rows = {row["recipe"]["id"]: row for row in data["recipes"]}
    # Any accidental customer-time network access makes the experiment fail.
    with (
        patch("app.services.recommendations.datetime", Frozen),
        patch("socket.socket.connect", side_effect=AssertionError("external network forbidden")),
    ):
        for s in scenarios:
            expected, blockers = oracle.run(s)
            received = actual(catalog, s)
            deterministic = received == actual(list(reversed(catalog)), s)
            expectations[s["id"]] = expected
            wanted, got = {r["id"] for r in expected}, {r["id"] for r in received}
            unique_ids.update(got)
            outputs.append(
                {
                    "id": s["id"],
                    "group": s["group"],
                    "pantry": s["pantry_level"],
                    "budget": s["budget"],
                    "returned": len(received),
                    "expected": len(expected),
                    "exact": received == expected,
                    "false_positive_ids": sorted(got - wanted),
                    "false_negative_ids": sorted(wanted - got),
                    "deterministic": deterministic,
                    "blockers": blockers,
                    "mean_pantry_coverage": float(
                        sum(
                            (Fraction(r["covered"], max(1, r["required"])) for r in received),
                            Fraction(0),
                        )
                        / len(received)
                    )
                    if received
                    else None,
                    "incomplete_costs": sum(r["cost"] is None for r in received),
                    "budget_violations": sum(
                        s["budget"] is not None and (r["cost"] is None or r["cost"] > s["budget"])
                        for r in received
                    ),
                    "restriction_denominator": len(received) if s.get("restrictions") else 0,
                    "restriction_violations": sum(
                        not safety(recipe_rows[r["id"]], s) for r in received
                    ),
                    "exclusion_denominator": len(received) if s.get("excluded_ingredients") else 0,
                    "exclusion_violations": sum(
                        any(
                            oracle.name(line) in s.get("excluded_ingredients", [])
                            for line in recipe_rows[r["id"]]["lines"]
                        )
                        for r in received
                    ),
                    "cook_now_denominator": len(received) if s.get("cook_now") else 0,
                    "cook_now_violations": sum(
                        s.get("cook_now", False) and r["covered"] != r["required"] for r in received
                    ),
                    "actual": received if received != expected else None,
                }
            )
            if not baseline and s["group"] == "core":
                for name, change in [
                    ("no_budget", {"budget": None}),
                    ("no_safety", {"restrictions": [], "excluded_ingredients": []}),
                ]:
                    relaxed = actual(catalog, {**s, **change})
                    ablations.append(
                        {
                            "scenario": s["id"],
                            "ablation": name,
                            "returned": len(relaxed),
                            "invalid_under_original": len({r["id"] for r in relaxed} - wanted),
                        }
                    )
    sensitivity = {}
    if not baseline:
        for name, floor, quantities in [
            ("direct", 5, True),
            ("direct_derived", 3, True),
            ("with_models", 1, True),
            ("with_fallback", 0, True),
            ("no_quantity_estimates", 0, False),
        ]:
            reference = Oracle(data, evidence_floor=floor, quantities=quantities)
            numeric = [s for s in scenarios if s["group"] == "core" and s["budget"] is not None]
            counts = [len(reference.run(s)[0]) for s in numeric]
            sensitivity[name] = {
                "scenarios": len(counts),
                "returned": sum(counts),
                "feasible_scenarios": sum(n > 0 for n in counts),
            }
    report = {
        "version": "phase1-evaluation-v1",
        "snapshot_sha256": snapshot_hash,
        "scenario_sha256": digest(dataset),
        "capture_time": data["captured_at"],
        "scenarios": len(outputs),
        "returned": sum(o["returned"] for o in outputs),
        "exact_scenarios": sum(o["exact"] for o in outputs),
        "feasible_scenarios": sum(o["returned"] > 0 for o in outputs),
        "false_positives": sum(len(o["false_positive_ids"]) for o in outputs),
        "false_negatives": sum(len(o["false_negative_ids"]) for o in outputs),
        "budget_violations": sum(o["budget_violations"] for o in outputs),
        "numeric_budget_denominator": sum(
            o["returned"] for o in outputs if o["budget"] is not None
        ),
        "unique_recipes": len(unique_ids),
        "deterministic_scenarios": sum(o["deterministic"] for o in outputs),
        "results": outputs,
        "ablations": ablations,
        "evidence_sensitivity": sensitivity,
    }
    for metric in ["restriction", "exclusion", "cook_now"]:
        report[metric + "_violations"] = sum(o[metric + "_violations"] for o in outputs)
        report[metric + "_denominator"] = sum(o[metric + "_denominator"] for o in outputs)
    filename = "baseline" if baseline else "results"
    (ROOT / (filename + ".json")).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not baseline:
        (ROOT / "expected.json").write_text(
            json.dumps(expectations, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps({k: v for k, v in report.items() if k not in {"results", "ablations"}}))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    result = evaluate(baseline=parser.parse_args().baseline)
    raise SystemExit(0 if result["exact_scenarios"] == result["scenarios"] else 1)
