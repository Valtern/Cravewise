"""Research evidence boundaries; no inference or network in ordinary CI."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from research.representation_study import examples
from research.representation_study.representations import (
    compact_text,
    fit_all_but_top,
    method_text,
    source_names,
    transform,
)
from research.representation_study.study import precision_bounds


def recipe(instructions, ingredients=None, metadata=None):
    return SimpleNamespace(
        name="Ginger fish",
        instructions=instructions,
        ingredients=[SimpleNamespace(ingredient=SimpleNamespace(normalized_name="fish"))],
        import_record=SimpleNamespace(
            data={"ingredients": ingredients or [], "semantic_metadata": metadata or {}}
        ),
    )


def test_compact_uses_source_clauses_without_inventing_texture_or_cuisine():
    r = recipe("1. Heat the oil.\n2. Fry the fish.\n3. Serve warm.\nSource: Crispy Thai fish")
    actual = compact_text(r)
    assert "Fry the fish." in actual and "Serve warm." in actual
    assert "Crispy" not in actual and "Thai" not in actual
    assert "Heat the oil" not in actual
    assert "Source:" not in method_text(r)
    assert r.instructions.endswith("Source: Crispy Thai fish")


def test_compact_includes_only_explicit_metadata_and_preserves_source_forms():
    r = recipe(
        "Steam until tender.",
        [{"original": "200g smoked fish", "canonical": "fish"}],
        {"cuisines": ["Chinese"], "native_title": "鱼"},
    )
    assert source_names(r) == ["smoked fish"]
    actual = compact_text(r, source_forms=True)
    assert "Cuisine: Chinese." in actual and "Ingredients: fish." in actual
    assert "smoked fish" in actual and "Steam until tender." in actual
    assert "鱼" not in actual  # native title isn't gratuitously fed to English MiniLM


def test_source_forms_prefers_publisher_english_and_falls_back_to_canonical():
    r = recipe(
        "Boil.",
        [
            {
                "original": "もち米 2合",
                "canonical": "glutinous rice",
                "literal_source_evidence": {
                    "public_form_evidence": {
                        "publisher_english_ingredient_same_native_index": {"name": "Glutinous rice"}
                    }
                },
            },
            {"original": "醤油", "canonical": "soy sauce"},
        ],
    )
    assert source_names(r) == ["Glutinous rice", "soy sauce"]


def test_postprocessing_fits_only_documents_and_removes_exact_shared_axis():
    docs = np.array([[3, 1, 0], [-3, 1, 0], [2, -1, 0], [-2, -1, 0]], dtype=float)
    mean, axis, variance = fit_all_but_top(docs)
    assert np.allclose(mean, docs.mean(axis=0))
    assert np.isclose(variance.sum(), 1)
    query = np.array([[100, 2, 3]], dtype=float)
    before = mean.copy(), axis.copy()
    changed = transform(query, mean, axis)
    assert np.allclose(changed @ axis, 0, atol=1e-6)
    assert np.allclose(np.linalg.norm(changed, axis=1), 1)
    assert np.array_equal(mean, before[0]) and np.array_equal(axis, before[1])


def test_full_catalog_precision_bounds_respect_unknowns_and_query_overrides():
    results = [
        {"group": "a", "id": "q1", "rankings": {"baseline": [1, 2, 3, 4, 5]}},
        {"group": "a", "id": "q2", "rankings": {"baseline": [1, 2, 3, 4, 5]}},
        {"group": "b", "id": "q3", "rankings": {"baseline": [9, 10, 11, 12, 13]}},
    ]
    labels = {
        "judgments": [
            {"group": "a", "recipe_id": 1, "grade_0_to_3": 3, "query_grades": {"q2": 0}},
            {"group": "a", "recipe_id": 2, "grade_0_to_3": 0},
        ]
    }
    bounds = precision_bounds(results, labels)["baseline"]
    # Intent groups, not paraphrase count, receive equal weight.
    assert np.isclose(bounds["lower"], 0.05)
    assert np.isclose(bounds["upper"], 0.85)


def test_postselection_examples_reject_changed_inputs_before_loading_catalog(tmp_path, monkeypatch):
    (tmp_path / "selection.json").write_text(json.dumps({"input_sha256": {"model": "old"}}))
    monkeypatch.setattr(examples, "signatures", lambda _: {"model": "changed"})
    monkeypatch.setattr(examples, "load", lambda _: pytest.fail("catalog opened before validation"))
    with pytest.raises(ValueError, match="Changed study inputs"):
        examples.run(tmp_path, tmp_path / "cache.json.gz", tmp_path)
