"""Reproduce saved-rank diagnostics without inference, training or live services."""

import hashlib
import json
from pathlib import Path

from research.cpu_distillation.data import read, write
from research.source_aware.evaluate import bounds
from research.token_late.analyze import analyze, blind_bundle
from research.token_late.experiment import MODES, summarize

ROOT = Path(__file__).parent


def matches(path, expected):
    raw = path.read_bytes()
    variants = [raw]
    if path.suffix != ".gz":
        lf = raw.replace(b"\r\n", b"\n")
        variants += [lf, lf.replace(b"\n", b"\r\n")]
    assert expected in {hashlib.sha256(b).hexdigest() for b in variants}, str(path)


def verify():
    frozen = read(ROOT / "frozen.json")
    for name, expected in frozen["files"].items():
        matches(ROOT / name, expected)
    for name, expected in frozen["inputs"].items():
        matches(Path(name), expected)
    result = read(ROOT / "results.json.gz")
    old = {r["id"]: r for r in read(ROOT.parent / "dish_stage/results.json.gz")["rows"]}
    labels = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    assert len(result["rows"]) == 73
    assert sum(r["kind"] == "consumed" for r in result["rows"]) == 48
    for row in result["rows"]:
        assert row["orders"]["ordinary"] == old[row["id"]]["orders"]["ordinary"]
        assert row["orders"]["current"] == old[row["id"]]["orders"]["current"]
        ordinary = row["orders"]["ordinary"]
        scores = {int(r): s for r, s in row["scores"].items()}
        expected = (
            ordinary
            if row["fallback"]
            else (sorted(ordinary[:50], key=lambda r: -scores[r]) + ordinary[50:])
        )
        assert row["orders"]["token_late"] == expected
        for order in row["orders"].values():
            assert len(order) == len(set(order)) == 884 and set(order) == set(ordinary)
        if row["kind"] == "consumed":
            for mode in MODES:
                assert row["metrics"][mode] == bounds(
                    row["orders"][mode], labels[row["id"]]["teacher"]["labels"]
                )
    assert result["summary"] == summarize(result["rows"])
    analysis = analyze(result)
    assert read(ROOT / "analysis.json") == analysis
    public, mapping = blind_bundle(result, analysis)
    assert public == read(ROOT / "audit-public.json")
    assert mapping == read(ROOT / "audit-private-mapping.json")
    sources = {c["card"]: c["source"] for pair in public for c in pair["cards"]}
    audit = read(ROOT / "audit-primary.json")
    assert len(audit["cards"]) == 20
    for card in audit["cards"]:
        assert card["quote"] in sources[card["card"]]
    report = {
        "complete_rankings": 73,
        "eligible_ids_preserved": 884,
        "consumed_query_metrics_reproduced": 48,
        "controlled_queries_reproduced": 25,
        "blind_audit_cards_reproduced": 20,
        "frozen_files_and_inputs_verified": True,
        "analysis_reproduced": True,
        "new_inference_calls": 0,
        "targeted_implementation_corrections_used": 0,
        "decision": "No promotion; the fixed quality gates fail. Stop after this one candidate.",
    }
    write(ROOT / "verification.json", report)
    return report


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
