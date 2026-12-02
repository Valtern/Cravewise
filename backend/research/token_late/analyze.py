"""Deterministic controls and blind source-audit selection; no new model calls."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from app.services.source_evidence import source_text
from research.cpu_distillation.data import read, write
from research.known_item.dataset import frozen_catalog
from research.token_late.experiment import MODES, summarize

ROOT = Path(__file__).parent


def analyze(result):
    frozen = read(ROOT.parent / "dish_stage/frozen.json")
    cases = {q["id"]: q for q in frozen["controlled"]}
    report = {"summary": summarize(result["rows"]), "controls": {}, "first_pairs": {}}
    consumed = [r for r in result["rows"] if r["kind"] == "consumed"]
    for mode in MODES:
        counts = Counter()
        for row in result["rows"]:
            if row["kind"] != "controlled":
                continue
            case = cases[row["id"]]
            positions = {rid: i for i, rid in enumerate(row["orders"][mode])}
            states = {s["recipe_id"]: s["state"] for s in case["source_states"]}
            good = [r for r, state in states.items() if state == "supported"]
            bad = [r for r, state in states.items() if state != "supported"]
            counts["supported_hit5"] += bool(set(good) & set(row["orders"][mode][:5]))
            for rid in row["orders"][mode][:5]:
                counts[states.get(rid, "unknown") + "_top5"] += 1
            for a in good:
                for b in bad:
                    counts[states[b] + "_pairs"] += 1
                    counts[states[b] + "_pairs_correct"] += positions[a] < positions[b]
        report["controls"][mode] = dict(counts)
        pairs = Counter()
        for row in consumed:
            a, b = row["first"]["ordinary"], row["first"][mode]
            key = (
                "unknown"
                if "unknown" in (a, b)
                else (
                    "win"
                    if a != "useful" and b == "useful"
                    else "loss"
                    if a == "useful" and b != "useful"
                    else "tie"
                )
            )
            pairs[key] += 1
        report["first_pairs"][mode] = dict(pairs)
    chosen = [r for r in consumed if r["orders"]["ordinary"][0] != r["orders"]["token_late"][0]]
    chosen.sort(
        key=lambda r: hashlib.sha256(("token-late-audit-v1:" + r["id"]).encode()).hexdigest()
    )
    report["audit_query_ids"] = [r["id"] for r in chosen[:10]]
    means = report["summary"]["token_late"]["means"]
    old, new = (report["controls"][m] for m in ("ordinary", "token_late"))
    report["initial_gates"] = {
        "known_useful_first_34": report["summary"]["token_late"]["first"]["useful"] >= 34,
        "known_useful_hit_37": round(means["useful_request_lower"] * 48) >= 37,
        "known_complete_hit_24": round(means["complete_request_lower"] * 48) >= 24,
        "no_more_control_contradictions": new.get("contradicted_top5", 0)
        <= old.get("contradicted_top5", 0),
        "no_fewer_control_hits": new.get("supported_hit5", 0) >= old.get("supported_hit5", 0),
        "local_latency": report["summary"]["added_latency"]["p95"] <= 0.5,
        "local_startup": result["startup_seconds"] <= 3,
        "local_peak_memory": result["memory"]["finished"]["peak_rss_bytes"] <= 1024**3,
    }
    return report


def blind_bundle(result, analysis):
    _, _, recipes, _ = frozen_catalog()
    rows = {r["id"]: r for r in result["rows"]}
    public, mapping = [], {}
    for index, qid in enumerate(analysis["audit_query_ids"]):
        row = rows[qid]
        order = sorted(
            ("ordinary", "token_late"),
            key=lambda m: hashlib.sha256((qid + m + "blind").encode()).hexdigest(),
        )
        cards = []
        for letter, mode in zip("AB", order, strict=True):
            code = f"{index + 1:02}{letter}"
            rid = row["orders"][mode][0]
            recipe = recipes[rid]
            cards.append(
                {
                    "card": code,
                    "source": source_text(recipe),
                    "source_url": recipe.import_record.source_url,
                }
            )
            mapping[code] = {"query_id": qid, "mode": mode, "recipe_id": rid}
        public.append({"case": f"{index + 1:02}", "craving": row["text"], "cards": cards})
    return public, mapping


if __name__ == "__main__":
    result = read(ROOT / "results.json.gz")
    analysis = analyze(result)
    write(ROOT / "analysis.json", analysis)
    public, mapping = blind_bundle(result, analysis)
    write(ROOT / "audit-public.json", public)
    write(ROOT / "audit-private-mapping.json", mapping)
    print(json.dumps(analysis, indent=2))
