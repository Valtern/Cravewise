import importlib.util
import json
import re
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "review_tool", Path(__file__).with_name("review_tool.py")
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def fixture():
    return {
        "queries": [
            {
                "id": f"q{q}",
                "text": "A synthetic craving",
                "constraints": {},
                "guarded": False,
                "cards": [
                    {
                        "card_id": f"blind-{q}-{c}",
                        "name": "Synthetic dish",
                        "evidence": {"ingredients": [], "instructions": "Cook."},
                        "source_url": "https://example.invalid",
                    }
                    for c in range(5)
                ],
            }
            for q in range(20)
        ],
        "scope": ["arm0"],
    }


def test_assignment_coverage_balance_overlap_and_blinding():
    a = tool.assign(fixture())
    assert a == tool.assign(fixture())
    sets = [set(x["card_id"] for x in rows) for rows in a]
    counts = [len(s) for s in sets]
    assert sorted(counts) == [28, 29, 29, 29]
    all_ids = set.union(*sets)
    assert len(all_ids) == 100
    assert sum(sum(card in s for s in sets) == 2 for card in all_ids) == 15
    assert all(sum(card in s for s in sets) in (1, 2) for card in all_ids)
    assert all(
        set(row) == {"query_id", "text", "constraints", "card_id", "name", "evidence"}
        for rows in a
        for row in rows
    )


def test_conversion_requires_explicit_adjudication_and_retains_numeric_types():
    mapping = {"blind-0-0": {"query_id": "q0", "recipe_id": 7}}
    rows = [{"query_id": "q0", "card_id": "blind-0-0", "grade": 2}]
    assert tool.convert(rows, mapping)["judgments"] == [
        {"query_id": "q0", "recipe_id": 7, "grade": 2}
    ]
    with pytest.raises(ValueError):
        tool.convert(rows + rows, mapping)
    with pytest.raises(ValueError):
        tool.convert([dict(rows[0], grade="unresolved")], mapping)
    with pytest.raises(ValueError):
        tool.convert([dict(rows[0], query_id="wrong")], mapping)


def test_converted_synthetic_rows_are_accepted_by_evaluator():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from research.culinary_cards.evaluate import evaluate

    ranking = {"arm0": [1, 2], "arm1": [2, 1], "arm2": [2, 1], "arm3": [1, 2]}
    run = {
        "results": [
            {
                "id": "q",
                "cluster": "independent-1",
                "answerability": "answerable",
                "eligible": [1, 2],
                "rankings": ranking,
                "slices": ["en"],
            }
        ]
    }
    mapping = {
        "blind-a": {"query_id": "q", "recipe_id": 1},
        "blind-b": {"query_id": "q", "recipe_id": 2},
    }
    adjudicated = [
        {"query_id": "q", "card_id": "blind-a", "grade": 0},
        {"query_id": "q", "card_id": "blind-b", "grade": 2},
    ]
    result = evaluate(run, tool.convert(adjudicated, mapping), samples=10)
    assert result["primary"]["arm2"]["useful_at_1"] == 1


def test_template_has_100_empty_intake_slots():
    import csv

    with (
        Path(__file__)
        .with_name("genuine-cravings-template.csv")
        .open(encoding="utf-8-sig", newline="") as f
    ):
        rows = list(csv.DictReader(f))
    assert len(rows) == 100
    assert [
        sum(r["cohort_slot"] == group for r in rows)
        for group in ("english_everyday", "cjk_mixed", "constrained")
    ] == [60, 20, 20]
    assert all(
        not any(v for k, v in r.items() if k not in ("slot_id", "cohort_slot")) for r in rows
    )


def test_short_sessions_preserve_blinded_assignments_and_isolate_saves(tmp_path):
    packet = fixture()
    src = tmp_path / "packet.json"
    src.write_text(json.dumps(packet))
    out = tmp_path / "kit"
    tool.build(src, out, cards_per_session=7)
    sessions = json.loads((out / "assignment-summary.json").read_bytes())["sessions_by_assignment"]
    seen_assignments = set()
    for group, original in enumerate(tool.assign(packet), 1):
        rows = []
        for filename, length in sessions[str(group)].items():
            html = (out / filename).read_text(encoding="utf-8")
            payload = re.search(r"const DATA\s*=\s*(.+?);\s*\n", html)
            assert payload
            data = json.loads(payload[1])
            assert data["assignment"] not in seen_assignments
            seen_assignments.add(data["assignment"])
            assert 0 < len(data["cards"]) == length <= 7
            rows.extend(data["cards"])
        assert rows == original
    with pytest.raises(ValueError, match="positive"):
        tool.build(src, tmp_path / "bad", cards_per_session=0)
