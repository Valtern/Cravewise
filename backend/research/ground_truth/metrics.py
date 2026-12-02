"""Request-level metrics with fixed denominators and explicit missingness."""

import argparse
from collections import Counter
from pathlib import Path

from research.craving_diagnosis.diagnose import read, write
from research.ground_truth.assessment import complete, signature, validate_review


def evaluate(bundle, gold, run, handling=None):
    validate_review(bundle, gold)
    if (
        gold["kind"] != "human_adjudication"
        or gold.get("independent_humans_confirmed") is not True
        or gold.get("status") != "human_adjudicated_pilot"
    ):
        raise ValueError("Metrics require adjudicated independent human assessments")
    if handling is not None and (
        handling.get("bundle_id") != bundle["id"]
        or handling.get("run_sha256") != signature(run)
        or handling.get("kind") != "human_response_adjudication"
        or handling.get("independent_humans_confirmed") is not True
    ):
        raise ValueError("Response utility needs independent human adjudication for this exact run")
    qids = {c["id"] for c in bundle["cases"]}
    if set(run) != qids or set(gold["queries"]) != qids:
        raise ValueError("All requests must remain in the denominator")
    totals = Counter()
    funnel = Counter()
    states = Counter()
    rows = []
    for qid in sorted(qids):
        output, judged = run[qid], gold["queries"][qid]
        shown = output["shown"]
        if len(shown) != len(set(shown)):
            raise ValueError("System output has duplicate recipes")
        if len(shown) > 5 or not set(shown) <= set(bundle["queries"][qid]["eligible"]):
            raise ValueError("Top-five output is too long or ineligible")
        if output["action"] not in {"recommend", "clarify", "no_match", "guidance"}:
            raise ValueError("Invalid response action")
        if not set(output["claims_complete"]) <= set(shown):
            raise ValueError("Complete claims must identify shown recipes")
        intent, cards = judged["intent"], judged["cards"]
        known_answer = any(complete(intent, card) for card in cards.values())
        state = (
            "answerable"
            if known_answer and intent["state"] != "underspecified"
            else intent["state"]
        )
        if state == "answerable" and not known_answer:
            state = "unresolved"
        states[state] += 1
        displayed = [cards.get(str(rid)) for rid in shown]
        unjudged = sum(c is None or c["outcome"] == "unresolved" for c in displayed)
        full = sum(complete(intent, c) for c in displayed)
        strict = any(complete(intent, c, strict=True) for c in displayed)
        useful = sum(
            c is not None and c["outcome"] in {"complete", "useful_partial"} for c in displayed
        )
        totals.update(
            shown=len(shown),
            judged=len(shown) - unjudged,
            full_cards=full,
            useful_cards=useful,
            unjudged=unjudged,
            full_shown=bool(full),
            strict=strict,
            useful_success=bool(useful),
            useful_upper=bool(useful or unjudged),
        )
        if state == "answerable":
            totals.update(
                answerable=1,
                success=bool(full),
                success_upper=bool(full or unjudged),
                false_abstention=output["action"] == "no_match",
                unnecessary_clarification=output["action"] == "clarify",
            )
            known_ids = {int(r) for r, c in cards.items() if complete(intent, c)}
            for method, ranking in bundle["queries"][qid].get("rankings", {}).items():
                funnel[method + "_known_complete50"] += bool(known_ids & set(ranking[:50]))
                funnel[method + "_known_complete10"] += bool(known_ids & set(ranking[:10]))
        totals.update(
            returned=bool(shown),
            unsuitable=sum(c is not None and c["outcome"] == "unsuitable" for c in displayed),
        )
        false_claims, unknown_claims = 0, 0
        for rid in output["claims_complete"]:
            card = cards.get(str(rid))
            if card is None or card["outcome"] == "unresolved":
                unknown_claims += 1
            elif card["outcome"] == "unsuitable" or any(
                card["conditions"][c["id"]]["state"] == "contradicted"
                for c in intent["conditions"]
                if c["importance"] == "essential"
            ):
                false_claims += 1
            elif not complete(intent, card):
                unknown_claims += 1
        totals.update(false_claims=false_claims, unknown_claims=unknown_claims)
        helpful = (True if full else None if unjudged else False) if state == "answerable" else None
        if state in {"unsupported", "underspecified"}:
            action = "no_match" if state == "unsupported" else "clarify"
            if output["action"] == action:
                decision = (handling or {}).get("responses", {}).get(qid)
                if decision is not None and decision.get("reason", "").strip():
                    helpful = decision["helpful"] is True
            else:
                helpful = False
        if helpful is not None:
            totals.update(handling_judged=1, helpful=helpful)
        rows.append(
            {
                "query_id": qid,
                "state": state,
                "complete_shown": bool(full),
                "strict_complete_shown": strict,
                "useful_shown": bool(useful),
                "unjudged_shown": unjudged,
                "helpful": helpful,
            }
        )
    n = len(qids)
    return {
        "queries": n,
        "final_states": dict(states),
        "complete_success5": {"numerator": totals["success"], "denominator": totals["answerable"]},
        "complete_success5_upper_numerator": totals["success_upper"],
        "useful_success5_bounds": [totals["useful_success"] / n, totals["useful_upper"] / n],
        "complete_p5_bounds": [
            totals["full_cards"] / (5 * n),
            (totals["full_cards"] + totals["unjudged"]) / (5 * n),
        ],
        "useful_p5_bounds": [
            totals["useful_cards"] / (5 * n),
            (totals["useful_cards"] + totals["unjudged"]) / (5 * n),
        ],
        "judged_exposure_fraction": [totals["judged"], totals["shown"]],
        "returned_request_fraction": [totals["returned"], n],
        "known_unsuitable_exposures": totals["unsuitable"],
        "known_opportunity_funnel": {
            "counts": dict(funnel),
            "denominator": totals["answerable"],
            "note": "Recall against observed complete answers only",
        },
        "displayed_complete_fraction": [totals["full_shown"], n],
        "strict_source_complete_shown": totals["strict"],
        "false_abstentions": totals["false_abstention"],
        "unnecessary_clarifications": totals["unnecessary_clarification"],
        "false_complete_claims": totals["false_claims"],
        "unjudged_complete_claims": totals["unknown_claims"],
        "overall_helpful": {"numerator": totals["helpful"], "denominator": n}
        if totals["handling_judged"] == n
        else None,
        "overall_helpful_bounds": [
            totals["helpful"] / n,
            (totals["helpful"] + n - totals["handling_judged"]) / n,
        ],
        "warning": "Stratified clustered pilot; not population accuracy or a 70% target test",
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["bundle", "gold", "run", "output"]:
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--handling", type=Path)
    args = parser.parse_args()
    write(
        args.output,
        evaluate(
            read(args.bundle),
            read(args.gold),
            read(args.run),
            read(args.handling) if args.handling else None,
        ),
    )
