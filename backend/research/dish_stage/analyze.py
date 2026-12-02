"""Derive missingness-aware diagnostics from saved complete rankings, no inference."""

from collections import Counter
from pathlib import Path

from research.cpu_distillation.data import read, write
from research.dish_stage.experiment import MODES

ROOT = Path(__file__).parent


def analyze(result, frozen, previous):
    consumed = [r for r in result["rows"] if r["kind"] == "consumed"]
    controlled = [r for r in result["rows"] if r["kind"] == "controlled"]
    cases = {q["id"]: q for q in frozen["controlled"]}
    report = {"consumed": {}, "controlled": {}, "opportunity": Counter()}
    for r in consumed:
        grades = {
            int(rid): max(range(4), key=lambda i: p[i])
            for rid, p in previous[r["id"]]["teacher"]["labels"].items()
        }
        for key, ids in [
            ("useful", {i for i, g in grades.items() if g <= 1}),
            ("complete", {i for i, g in grades.items() if g == 0}),
        ]:
            report["opportunity"][key + "_observed_anywhere"] += bool(ids)
            report["opportunity"][key + "_dense50"] += bool(ids & set(r["orders"]["ordinary"][:50]))
            report["opportunity"][key + "_stage_pool"] += bool(ids & set(r["pool"]))
    for mode in MODES:
        broad = [r for r in consumed if not r["plan"]["identity"]]
        counter = Counter()
        for r in consumed:
            a, b = r["first"][mode], r["first"]["ordinary"]
            if "unknown" in (a, b):
                counter["first_pair_unknown"] += 1
            else:
                difference = int(a == "useful") - int(b == "useful")
                counter[{1: "first_wins", 0: "first_ties", -1: "first_losses"}[difference]] += 1
        counter["broad_queries"] = len(broad)
        counter["broad_changed_orders"] = sum(
            r["orders"][mode] != r["orders"]["ordinary"] for r in broad
        )
        counter["broad_useful_hit_wins"] = sum(
            r["metrics"][mode]["useful_request_lower"]
            > r["metrics"]["ordinary"]["useful_request_lower"]
            for r in broad
        )
        counter["broad_useful_hit_losses"] = sum(
            r["metrics"][mode]["useful_request_lower"]
            < r["metrics"]["ordinary"]["useful_request_lower"]
            for r in broad
        )
        report["consumed"][mode] = dict(counter)
        counter = Counter()
        details = []
        for r in controlled:
            q = cases[r["id"]]
            order = r["orders"][mode]
            pos = {rid: i for i, rid in enumerate(order)}
            states = {s["recipe_id"]: s["state"] for s in q["source_states"]}
            positives = [rid for rid, state in states.items() if state == "supported"]
            negatives = [rid for rid, state in states.items() if state != "supported"]
            for p in positives:
                for n in negatives:
                    kind = states[n]
                    counter["pair_" + kind + "_total"] += 1
                    counter["pair_" + kind + "_correct"] += pos[p] < pos[n]
            counter["supported_hit5"] += bool(set(positives) & set(order[:5]))
            counter["queries_with_audited_supported"] += bool(positives)
            counter["known_contradictions_top5"] += sum(
                states.get(rid) == "contradicted" for rid in order[:5]
            )
            counter["supported_cards_top5"] += sum(
                states.get(rid) == "supported" for rid in order[:5]
            )
            counter["unknown_cards_top5"] += sum(
                states.get(rid, "unknown") == "unknown" for rid in order[:5]
            )
            if q["identity"] and not q["ambiguous"]:
                good = q["identity_supported_ids"]
                bad = set(q["identity_compared_ids"]) - set(good)
                for p in good:
                    for n in bad:
                        counter["identity_pair_total"] += 1
                        counter["identity_pair_correct"] += pos[p] < pos[n]
            if not q["identity"]:
                counter["broad_total"] += 1
                counter["broad_exact_ordinary"] += order == r["orders"]["ordinary"]
            details.append(
                {
                    "id": r["id"],
                    "status": r["status"],
                    "top5": order[:5],
                    "audited_positions": {str(rid): pos[rid] + 1 for rid in states},
                }
            )
        report["controlled"][mode] = {"counts": dict(counter), "rows": details}
    report["controlled_fallbacks"] = Counter(r["current_fallback"] or "applied" for r in controlled)
    report["consumed_fallbacks"] = Counter(r["current_fallback"] or "applied" for r in consumed)
    report["gates"] = {}
    for mode in ("fields", "identity", "conditions"):
        summary = result["summary"][mode]
        report["gates"][mode] = {
            "first_at_least_34": summary["first_known_useful"] >= 34,
            "useful_hits_at_least_37": summary["means"]["useful_request_lower"] * 48 >= 37,
            "complete_hits_at_least_24": summary["means"]["complete_request_lower"] * 48 >= 24,
        }
    return report


if __name__ == "__main__":
    result = analyze(
        read(ROOT / "results.json.gz"),
        read(ROOT / "frozen.json"),
        read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"],
    )
    write(ROOT / "analysis.json", result)
    print(
        __import__("json").dumps({k: v for k, v in result.items() if k != "controlled"}, indent=2)
    )
