"""No model download or inference is required by ordinary CI."""

import gzip
import json
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError
from test_recommendations import meal, requirement

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic
from app.services.recommendations import recommend_from_candidates
from research.phase1.snapshot import candidates, load

ROOT = Path(__file__).resolve().parents[1] / "research/phase2"


@pytest.fixture
def frozen_query_vectors(monkeypatch):
    queries = json.loads((ROOT / "queries.json").read_text())
    encodings = json.loads(gzip.decompress((ROOT / "encodings.json.gz").read_bytes()))
    vectors = {
        q["query"]: np.array(encodings["queries"][q["id"]], dtype=np.float32) for q in queries
    }
    monkeypatch.setattr(semantic, "query_vector", lambda q: vectors[q])
    return queries


@pytest.mark.parametrize("value", [None, 17, [], "x" * 301, " " * 301, "rice\x00"])
def test_craving_is_strict_and_bounded_before_normalizing(value):
    with pytest.raises(ValidationError):
        MealSearchConstraints(budget=None, craving=value)


def test_whitespace_and_unicode_are_predictable():
    assert MealSearchConstraints(budget=None, craving="  warm\n cream  ").craving == "warm cream"
    assert MealSearchConstraints(budget=None, craving="熱湯").craving == "熱湯"


@pytest.mark.parametrize(
    "query,status",
    [
        ("", "empty"),
        ("I want food", "vague"),
        ("anything tasty", "vague"),
        ("no peanuts", "restriction_guidance"),
        ("without chicken", "restriction_guidance"),
        ("gluten-free pasta", "restriction_guidance"),
        ("vegan curry", "restriction_guidance"),
    ],
)
def test_empty_vague_and_restrictions_do_not_invoke_inference(monkeypatch, query, status):
    monkeypatch.setattr(semantic, "score_documents", lambda *a: pytest.fail("inference"))
    response = recommend_from_candidates(
        [meal([requirement()])], MealSearchConstraints(budget=None, craving=query)
    )
    assert response.craving_status == status
    assert response.total_feasible == 1
    assert response.recommendations[0].craving is None


@pytest.mark.parametrize(
    "rules",
    [
        {"excluded_ingredients": ["peanut"]},
        {"restrictions": ["peanut"]},
        {"budget": 0},
        {"cook_now": True, "available_ingredients": ["rice"]},
    ],
)
def test_semantics_never_sees_hard_rejected_recipes(monkeypatch, rules):
    allowed = meal([requirement("rice", price="0")], name="Plain rice", id=1)
    rejected = meal(
        [requirement("peanut", price="100")], name="Perfect craving", id=2, tags=["contains-peanut"]
    )

    def scores(query, documents):
        assert len(documents) == 1 and "Perfect craving" not in documents[0]
        return [(0.9, 0.0)]

    monkeypatch.setattr(semantic, "score_documents", scores)
    response = recommend_from_candidates(
        [rejected, allowed], MealSearchConstraints(**{"budget": None, "craving": "creamy", **rules})
    )
    assert [r.id for r in response.recommendations] == [1]


def test_semantics_ranks_before_pagination_with_phase1_ties(monkeypatch):
    recipes = [meal([requirement()], name=f"Meal {i}", id=i) for i in range(1, 6)]
    monkeypatch.setattr(
        semantic,
        "score_documents",
        lambda q, docs: [(0.9 if "Meal 5." in d else 0.5, 0.0) for d in docs],
    )

    def request(offset=0, limit=100):
        return recommend_from_candidates(
            recipes,
            MealSearchConstraints(budget=None, craving="creamy", offset=offset, limit=limit),
        )

    all_ = request()
    pages = [request(offset=i, limit=2) for i in range(0, 6, 2)]
    assert [r.id for r in all_.recommendations] == [5, 1, 2, 3, 4]
    assert [r.id for p in pages for r in p.recommendations] == [5, 1, 2, 3, 4]
    assert len({p.catalog_revision for p in pages}) == 1
    assert request().model_dump() == all_.model_dump()


def test_weak_matches_keep_semantic_order_and_stable_pagination(monkeypatch):
    recipes = [meal([requirement()], name=f"Meal {i}", id=i) for i in range(1, 6)]
    scores = {1: 0.10, 2: 0.15, 3: 0.15, 4: 0.05, 5: 0.20}
    monkeypatch.setattr(
        semantic,
        "score_documents",
        lambda q, docs: [
            (next(score for i, score in scores.items() if f"Meal {i}." in d), 0.0) for d in docs
        ],
    )
    constraints = MealSearchConstraints(budget=None, craving="smoky", limit=2)
    pages = [
        recommend_from_candidates(recipes, constraints.model_copy(update={"offset": offset}))
        for offset in range(0, 6, 2)
    ]
    assert [r.id for page in pages for r in page.recommendations] == [5, 2, 3, 1, 4]
    assert all(page.craving_status == "weak_match" for page in pages)
    assert all(r.craving.cosine < 0.22 for page in pages for r in page.recommendations)
    assert len({page.catalog_revision for page in pages}) == 1


@pytest.mark.parametrize("failure", [OSError, ValueError, RuntimeError])
def test_inference_failure_preserves_phase1_result(monkeypatch, failure):
    recipes = [meal([requirement()], name="B", id=2), meal([requirement()], name="A", id=1)]
    before = recommend_from_candidates(recipes, MealSearchConstraints(budget=None))

    def fail(*args):
        raise failure("must not be exposed")

    monkeypatch.setattr(semantic, "score_documents", fail)
    after = recommend_from_candidates(recipes, MealSearchConstraints(budget=None, craving="creamy"))
    assert after.craving_status == "unavailable"
    assert after.recommendations == before.recommendations
    assert after.catalog_revision == before.catalog_revision


def test_unsupported_catalog_and_no_candidates(monkeypatch):
    monkeypatch.setattr(semantic, "score_documents", lambda *a: [(0.05, 0)])
    recipes = [meal([requirement()])]
    response = recommend_from_candidates(
        recipes, MealSearchConstraints(budget=None, craving="moon rocks")
    )
    assert response.craving_status == "weak_match"
    response = recommend_from_candidates(recipes, MealSearchConstraints(budget=0, craving="creamy"))
    assert response.craving_status == "no_candidates" and not response.recommendations


def test_changed_recipe_cannot_use_stale_embedding(frozen_query_vectors):
    recipes = candidates(load(ROOT / "catalog.json.gz")[0])
    selected = next(r for r in recipes if r.id == 398)
    query = "A creamy chicken dinner"
    before = recommend_from_candidates(
        [selected], MealSearchConstraints(budget=None, craving=query)
    )
    assert before.craving_status == "semantic"
    old = semantic.fingerprint(semantic.recipe_text(selected))
    selected.instructions += "\nChanged authored preparation."
    # Add within the method, not after the attribution footer excluded from indexing.
    selected.instructions = "New method. " + selected.instructions
    assert semantic.fingerprint(semantic.recipe_text(selected)) != old
    after = recommend_from_candidates([selected], MealSearchConstraints(budget=None, craving=query))
    assert after.craving_status == "unavailable" and after.total_feasible == 1
    assert after.catalog_revision != before.catalog_revision


def test_representation_omits_boilerplate_without_inventing_descriptors():
    recipe = meal([requirement("rice")])
    recipe.instructions = "Simmer gently.\n\nAdapted from Wikibooks contributors: fake attribution"
    text = semantic.recipe_text(recipe)
    assert "Simmer gently." in text and "rice" in text
    assert "fake attribution" not in text and "creamy" not in text


def test_real_semantic_fixture_finds_nonlexical_matches_and_respects_scope(frozen_query_vectors):
    recipes = candidates(load(ROOT / "catalog.json.gz")[0])
    response = recommend_from_candidates(
        recipes,
        MealSearchConstraints(
            budget=None, craving="I want something warm and comforting in a bowl", limit=5
        ),
    )
    assert response.craving_status == "semantic"
    assert any("Soup" in r.name or "Stew" in r.name for r in response.recommendations)
    assert all(r.recipe_kind in {"main", "breakfast"} for r in response.recommendations)
    assert any(r.craving.lexical == 0 for r in response.recommendations)
    assert all(r.craving.representation_sha256 for r in response.recommendations)


def test_api_invalid_craving_and_safe_fallback(catalog_client, monkeypatch):
    for query in [None, 1, "x" * 301]:
        assert (
            catalog_client.post(
                "/api/v1/recommendations", json={"budget": None, "craving": query}
            ).status_code
            == 422
        )
    monkeypatch.setattr(semantic, "score_documents", lambda *a: (_ for _ in ()).throw(OSError()))
    response = catalog_client.post(
        "/api/v1/recommendations", json={"budget": None, "craving": "creamy"}
    )
    assert response.status_code == 200 and response.json()["craving_status"] == "unavailable"


def test_source_property_relevance_experiment_is_reproducible(frozen_query_vectors):
    from research.phase2.run import judgment, metrics

    result = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
    assert len(frozen_query_vectors) == 24
    summary = result["summary"]["all"]
    assert summary["dense"]["ndcg5"] > summary["lexical"]["ndcg5"]
    assert summary["dense"]["ndcg5"] > summary["phase1"]["ndcg5"]
    assert metrics([1, 2], {1: 2, 2: 0})["ndcg5"] == 1
    row = {
        "recipe": {"name": "Rice", "instructions": "Boil.", "prep_minutes": None},
        "ingredient_names": ["rice"],
    }
    assert judgment(row, {"criteria": [{"minutes_lte": 30}]})[0] == 0


def test_offline_experiment_recomputes_recorded_results(tmp_path, monkeypatch):
    import shutil

    from research.phase2 import run

    expected = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
    for name in ["catalog.json.gz", "queries.json", "encodings.json.gz", "recipe_vectors.json.gz"]:
        shutil.copyfile(ROOT / name, tmp_path / name)
    monkeypatch.setattr(run, "ROOT", tmp_path)
    run.run()
    actual = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    assert actual == expected
