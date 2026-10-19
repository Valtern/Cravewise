"""The optional verifier reranks feasible recipes and fails back to MiniLM."""

from types import SimpleNamespace

import pytest
from test_recommendations import meal, requirement

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic
from app.services.recommendations import recommend_from_candidates


@pytest.fixture
def prepared(monkeypatch):
    monkeypatch.setattr(
        semantic, "get_settings", lambda: SimpleNamespace(semantic_verifier_enabled=True)
    )
    monkeypatch.setattr(
        semantic,
        "score_documents",
        lambda query, texts: [(0.8 - i * 0.01, 0) for i, _ in enumerate(texts)],
    )


def test_optional_pipeline_is_applied_before_pagination_and_preserves_membership(
    monkeypatch, prepared
):
    class Pipeline:
        def rank(self, query, order, evidence, names):
            assert set(order) == set(evidence) == set(names) == {1, 2, 3}
            return list(reversed(order)), {key: 2 + i / 10 for i, key in enumerate(order)}

    monkeypatch.setattr(semantic, "get_craving_pipeline", lambda: Pipeline())
    recipes = [meal([requirement()], id=i, name=f"Food {i}") for i in [1, 2, 3]]
    pages = [
        recommend_from_candidates(
            recipes, MealSearchConstraints(budget=None, craving="crispy chicken", offset=i, limit=1)
        )
        for i in range(3)
    ]
    assert [r.id for p in pages for r in p.recommendations] == [3, 2, 1]
    assert all(p.total_feasible == 3 for p in pages)
    assert len({p.catalog_revision for p in pages}) == 1
    assert pages[0].recommendations[0].craving.policy == "source-verified-top20-v1"


def test_reranker_failure_retains_dense_order(monkeypatch, prepared):
    def fail():
        raise RuntimeError("private diagnostic must not escape")

    monkeypatch.setattr(semantic, "get_craving_pipeline", fail)
    recipes = [meal([requirement()], id=i, name=f"Food {i}") for i in [1, 2]]
    response = recommend_from_candidates(
        recipes, MealSearchConstraints(budget=None, craving="crispy chicken")
    )
    assert [r.id for r in response.recommendations] == [1, 2]
    assert all(r.craving.policy == "cosine-phase1-ties-v1" for r in response.recommendations)


@pytest.mark.parametrize(
    "rules",
    [
        {"excluded_ingredients": ["peanut"]},
        {"restrictions": ["peanut"]},
        {"budget": 0},
        {"cook_now": True, "available_ingredients": ["rice"]},
    ],
)
def test_verifier_never_sees_phase1_rejected_recipes(monkeypatch, prepared, rules):
    class Pipeline:
        def rank(self, query, order, evidence, names):
            assert order == [1] and set(evidence) == {1}
            return order, {1: 2.5}

    monkeypatch.setattr(semantic, "get_craving_pipeline", lambda: Pipeline())
    recipes = [
        meal([requirement("rice", price="0")], id=1),
        meal([requirement("peanut", price="100")], id=2, tags=["contains-peanut"]),
    ]
    result = recommend_from_candidates(
        recipes,
        MealSearchConstraints(**{"budget": None, "craving": "crispy rice", **rules}),
    )
    assert [r.id for r in result.recommendations] == [1]
