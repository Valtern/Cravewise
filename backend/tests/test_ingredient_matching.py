"""Authored adversarial fixtures; these are safety tests, not empirical benchmark labels."""

import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.data.ingredient_matching import Matcher, blockers, normalize_label
from app.data.ingredient_matching_train import fit, reviewed_data


def small_matcher():
    canonical = [
        {"name": name, "unit": unit, "tags": tags}
        for name, unit, tags in [
            ("green onion", "g", []),
            ("lemon", "g", []),
            ("lemon juice", "ml", []),
            ("chicken breast", "g", ["contains-chicken"]),
            ("milk", "ml", ["contains-dairy"]),
        ]
    ]
    rows = [
        {
            "label": i["name"],
            "canonical": i["name"],
            "source": "canonical",
            "evidence": ["authored CI fixture"],
        }
        for i in canonical
    ]
    rows += [
        {
            "label": "青蔥",
            "canonical": "green onion",
            "source": "taichung",
            "evidence": ["authored CI fixture"],
        },
        {
            "label": "spring onion",
            "canonical": "green onion",
            "source": "recipe",
            "evidence": ["authored CI fixture"],
        },
    ]
    rejected = [{"label": "肉雞", "source": "taichung", "reason": "Whole bird differs from cut"}]
    return Matcher(fit(canonical, rows, rejected, (2, 4)))


def test_unicode_normalization_preserves_identity_modifiers():
    assert normalize_label("  甘藍（平地高麗菜） ") == "甘藍 平地高麗菜"
    assert normalize_label("ＤＲＩＥＤ Mushroom") == "dried mushroom"
    assert normalize_label("raw rice") != normalize_label("cooked rice")
    for bad in ["", "---", "x" * 513, None]:
        with pytest.raises(ValueError):
            normalize_label(bad)


def test_source_scoped_review_and_determinism_without_http_or_database():
    m = small_matcher()
    with patch("urllib.request.urlopen", side_effect=AssertionError("HTTP forbidden")):
        result = m.rank("青蔥", "taichung", unit="g")
        assert result == m.rank("青蔥", "taichung", unit="g")
        assert result["status"] == "likely_match"
        assert result["candidates"][0]["canonical"] == "green onion"
        assert result["catalog_mutations"] == 0
        assert not result["automatic_merge_authorized"]
        assert m.rank("青蔥", "moa-trade")["status"] == "uncertain"
        assert m.rank("spring onion")["candidates"][0]["canonical"] == "green onion"


@pytest.mark.parametrize(
    "label,name,axis",
    [
        ("whole chicken", "chicken breast", "acquisition"),
        ("lemon juice", "lemon", "part"),
        ("dried mushroom", "mushroom", "preparation"),
        ("peanut pod", "peanut kernel", "part"),
        ("milk", "cream", "dairy_identity"),
        ("tomato paste", "tomato", "acquisition"),
        ("salmon", "white fish", "fish_identity"),
        ("raw rice", "cooked rice", "preparation"),
        ("coriander seed", "coriander leaf", "part"),
    ],
)
def test_hard_identity_form_blockers(label, name, axis):
    result = blockers(label, {"name": name, "unit": "g", "tags": []})
    assert any(reason.startswith(axis) for reason in result)


def test_high_exact_score_cannot_override_units_tags_or_review_context():
    m = small_matcher()
    for context, reason in [
        ({"unit": "g"}, "unit_incompatible"),
        ({"unit": "cup"}, "unit_unresolved"),
        ({"tags": []}, "restriction_meaning"),
        ({"identity_resolved": False}, "uncertain_source_identity"),
        ({"rights_reviewed": False}, "rights_review_required"),
    ]:
        result = m.rank("milk", "canonical", **context)
        top = result["candidates"][0]
        assert top["score"] == 1
        assert any(reason in r for r in top["blockers"])
        assert result["status"] != "likely_match"
    assert m.rank("肉雞", "taichung")["status"] == "blocked"


def test_safe_json_integrity_and_failure_behavior(tmp_path):
    m = small_matcher()
    payload = json.dumps(m.artifact).encode()
    artifact, manifest = tmp_path / "artifact.json", tmp_path / "manifest.json"
    artifact.write_bytes(payload)
    manifest.write_text(json.dumps({"artifact_sha256": hashlib.sha256(payload).hexdigest()}))
    assert Matcher.load(artifact, manifest).rank("spring onion") == m.rank("spring onion")
    artifact.write_bytes(payload + b" ")
    with pytest.raises(ValueError, match="integrity"):
        Matcher.load(artifact, manifest)
    with pytest.raises(FileNotFoundError):
        Matcher.load(tmp_path / "missing.json", manifest)
    bad = m.artifact | {"idf": {"x": float("nan")}}
    with pytest.raises(ValueError, match="schema"):
        Matcher(bad)


def test_frozen_artifact_and_training_semantics():
    data = reviewed_data()
    assert len(data["canonical"]) == 263
    assert {r["canonical"] for r in data["rows"]} <= {r["name"] for r in data["canonical"]}
    assert all(r["evidence"] for r in data["rows"])
    assert not {(r["source"], r["label"]) for r in data["unresolved"]} & {
        (r["source"], r["label"]) for r in data["rejected"]
    }
    assert any(r["label"] == "dried oregano" for r in data["conflicts"])
    matcher = Matcher.load()
    assert len(matcher.canonical) == 263
    assert matcher.rank("檸檬綠文心蘭", "moa-trade")["status"] == "blocked"
    assert matcher.rank("scallion")["status"] == "likely_match"
    assert matcher.rank("spring onion")["status"] == "blocked"
    root = Path(__file__).parents[1] / "app"
    for path in [
        root / "main.py",
        root / "services/recommendations.py",
        root / "data/price_sync.py",
    ]:
        assert "ingredient_matching" not in path.read_text(encoding="utf8")


def test_customer_recommendations_never_call_matcher_or_http(catalog_client):
    with (
        patch.object(Matcher, "rank", side_effect=AssertionError("Customer matcher forbidden")),
        patch("urllib.request.urlopen", side_effect=AssertionError("Customer HTTP forbidden")),
    ):
        pantry = [r["name"] for r in catalog_client.get("/api/v1/ingredients").json()]
        body = {"budget": 0, "available_ingredients": pantry}
        first = catalog_client.post("/api/v1/recommendations", json=body)
        again = catalog_client.post("/api/v1/recommendations", json=body)
        assert first.status_code == 200 and first.json() == again.json()
        assert first.json()["total_feasible"] > 0


def test_manual_cli_audit_has_no_catalog_write_option(tmp_path):
    import subprocess
    import sys

    report = tmp_path / "audit.json"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "app.data.ingredient_matching",
            "--label",
            "scallion",
            "--benchmark",
            "--report",
            str(report),
        ],
        check=True,
        capture_output=True,
    )
    result = json.loads(report.read_text(encoding="utf8"))
    assert result["mode"] == "audit_only" and result["catalog_mutations"] == 0
    assert result["resources"]["artifact_bytes"] < 500_000
    attempt = subprocess.run(
        [sys.executable, "-m", "app.data.ingredient_matching", "--write"], capture_output=True
    )
    assert attempt.returncode != 0
