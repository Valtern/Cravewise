"""Reproduce metrics and audit integrity without models, network or new judgments."""

import hashlib
import json
from pathlib import Path

from app.services import semantic
from app.services.source_evidence import source_text
from research.cpu_distillation.data import read
from research.dish_stage.analyze import analyze
from research.dish_stage.experiment import MODES, summarize
from research.dish_stage.rank import abstains, field_orders, field_rank, head, validate_plan
from research.known_item.dataset import frozen_catalog
from research.source_aware.evaluate import bounds

ROOT = Path(__file__).parent


def digest(path):
    raw = path.read_bytes() if path.suffix == ".gz" else path.read_text(encoding="utf-8").encode()
    return hashlib.sha256(raw).hexdigest()


def verify():
    manifest = read(ROOT / "manifest.json")
    for name, expected in manifest["files"].items():
        assert (ROOT / name).resolve().parent == ROOT.resolve()
        assert digest(ROOT / name) == expected, name
    _, sha, recipes, eligible = frozen_catalog()
    frozen, result = read(ROOT / "frozen.json"), read(ROOT / "results.json.gz")
    assert sha == result["snapshot_sha256"] == frozen["snapshot_sha256"]
    # The original Windows invocation hashed CRLF bytes. The commit/manifest
    # binds normalized LF text; accept only those two explicit newline forms.
    frozen_text = (ROOT / "frozen.json").read_text(encoding="utf-8").encode()
    assert result["frozen_sha256"] in {
        hashlib.sha256(frozen_text).hexdigest(),
        hashlib.sha256(frozen_text.replace(b"\n", b"\r\n")).hexdigest(),
    }
    old = {r["id"]: r for r in read(ROOT.parent / "source_aware/ranking-head8-v2.json.gz")["rows"]}
    previous = read(ROOT.parent / "cpu_distillation/evaluation.json.gz")["results"]
    assert len(result["rows"]) == 73 and len(frozen["controlled"]) == 25
    titles = {r: recipes[r].name for r in eligible}
    ingredients = {
        r: ", ".join(sorted(x.ingredient.normalized_name for x in recipes[r].ingredients))
        for r in eligible
    }
    for q in frozen["controlled"]:
        for state in q["source_states"]:
            assert all(s in source_text(recipes[state["recipe_id"]]) for s in state["quotes"])
    for row in result["rows"]:
        validate_plan(row["text"], frozen["plans"][row["id"]])
        assert row["plan"] == frozen["plans"][row["id"]]
        assert row["status"] == semantic.query_status(row["text"])
        ordinary = row["orders"]["ordinary"]
        for ids in row["orders"].values():
            assert len(ids) == len(set(ids)) == 884 and set(ids) == set(eligible)
        if abstains(row["plan"], row["status"]):
            assert row["orders"]["identity"] == row["orders"]["conditions"] == ordinary
        channels = field_orders(row["text"], ordinary, titles, ingredients)
        assert row["pool"] == head(ordinary, channels[0])
        assert row["stage_abstained"] == abstains(row["plan"], row["status"])
        assert row["orders"]["fields"] == (
            ordinary if row["status"] else field_rank(ordinary, channels)
        )
        if row["kind"] == "consumed":
            assert ordinary == old[row["id"]]["orders"]["ordinary"]
            assert row["orders"]["current"] == old[row["id"]]["orders"]["experimental"]
            labels = previous[row["id"]]["teacher"]["labels"]
            assert row["metrics"] == {m: bounds(row["orders"][m], labels) for m in MODES}
            grades = {int(rid): max(range(4), key=lambda i: p[i]) for rid, p in labels.items()}
            assert row["first"] == {
                mode: (
                    "unknown"
                    if ids[0] not in grades
                    else "useful"
                    if grades[ids[0]] <= 1
                    else "other"
                )
                for mode, ids in row["orders"].items()
            }
    for case, audit in zip(
        read(ROOT / "audit-input.json")["cases"],
        read(ROOT / "audit-primary.json")["rows"],
        strict=True,
    ):
        assert case["id"] == audit["id"]
        for source, judgment in zip(case["recipes"], audit["judgments"], strict=True):
            assert source["source"] == source_text(recipes[source["recipe_id"]])
            assert all(quote in source["source"] for quote in judgment["quotes"])
    assert result["summary"] == summarize(result["rows"])
    assert read(ROOT / "analysis.json") == analyze(result, frozen, previous)
    print(
        json.dumps(
            {
                "artifacts": len(manifest["files"]),
                "complete_orders": 73 * 5,
                "consumed_queries": 48,
                "controlled_queries": 25,
                "source_audit_cards": 16,
                "old_rankings_exact": True,
                "membership_and_abstention": "exact",
                "inference": False,
            }
        )
    )


if __name__ == "__main__":
    verify()
