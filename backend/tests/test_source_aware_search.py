"""Opt-in source ranking cannot change Ordinary or cross the Phase 1 boundary."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from test_recommendations import meal, requirement

from app.schemas.constraints import MealSearchConstraints
from app.services import semantic, source_aware
from app.services.search import recommend_from_candidates


@pytest.fixture
def baseline(monkeypatch):
    monkeypatch.setattr(
        semantic,
        "score_documents",
        lambda q, docs: [(0.8 - i * 0.01, 0) for i, _ in enumerate(docs)],
    )
    monkeypatch.setattr(
        source_aware, "get_settings", lambda: SimpleNamespace(experimental_search_enabled=True)
    )


def test_ordinary_default_and_mode_validation():
    assert MealSearchConstraints(budget=None).search_mode == "ordinary"
    for value in [None, "gpu", "Experimental", 1, [], True]:
        with pytest.raises(ValidationError):
            MealSearchConstraints(budget=None, search_mode=value)


def test_ordinary_never_loads_or_calls_experimental(monkeypatch, baseline):
    monkeypatch.setattr(source_aware, "get_engine", lambda: pytest.fail("experimental load"))
    rows = [meal([requirement()], id=i, name=f"Food {i}") for i in [1, 2]]
    response = recommend_from_candidates(
        rows, MealSearchConstraints(budget=None, craving="crispy rice")
    )
    explicit = recommend_from_candidates(
        rows, MealSearchConstraints(budget=None, craving="crispy rice", search_mode="ordinary")
    )
    assert response == explicit
    assert response.applied_search_mode == "ordinary"
    assert response.experimental_status == "not_requested"


def test_experimental_ranks_before_paging_and_keeps_all_eligible(monkeypatch, baseline):
    class Engine:
        def rank(self, query, order, evidence, scores):
            assert set(order) == set(evidence) == set(scores) == {1, 2, 3}
            return list(reversed(order)), {rid: float(rid) for rid in order}

    monkeypatch.setattr(source_aware, "get_engine", lambda: Engine())
    rows = [meal([requirement()], id=i, name=f"Food {i}") for i in [1, 2, 3]]
    results = [
        recommend_from_candidates(
            rows,
            MealSearchConstraints(
                budget=None, craving="crispy rice", search_mode="experimental", limit=1, offset=i
            ),
        )
        for i in range(3)
    ]
    assert [r.id for p in results for r in p.recommendations] == [3, 2, 1]
    assert all(p.total_feasible == 3 and p.applied_search_mode == "experimental" for p in results)
    assert len({p.catalog_revision for p in results}) == 1
    assert all(p.recommendations[0].craving.policy == source_aware.POLICY for p in results)


@pytest.mark.parametrize(
    "rules",
    [
        {"excluded_ingredients": ["peanut"]},
        {"restrictions": ["peanut"]},
        {"budget": 0},
        {"cook_now": True, "available_ingredients": ["rice"]},
    ],
)
def test_experimental_never_receives_hard_rejected_recipes(monkeypatch, baseline, rules):
    class Engine:
        def rank(self, query, order, evidence, scores):
            assert order == [1] and set(evidence) == {1}
            return order, {1: 1.0}

    monkeypatch.setattr(source_aware, "get_engine", lambda: Engine())
    rows = [
        meal([requirement("rice", price="0")], id=1),
        meal([requirement("peanut", price="100")], id=2, tags=["contains-peanut"]),
    ]
    response = recommend_from_candidates(
        rows,
        MealSearchConstraints(
            **{"budget": None, "craving": "crispy rice", "search_mode": "experimental", **rules}
        ),
    )
    assert [r.id for r in response.recommendations] == [1]


@pytest.mark.parametrize(
    "query", ["", "anything tasty", "no peanuts", "without cream", "vegan curry"]
)
def test_guards_do_not_start_experimental_compute(monkeypatch, query):
    monkeypatch.setattr(source_aware, "get_engine", lambda: pytest.fail("guard bypass"))
    result = recommend_from_candidates(
        [meal([requirement()])],
        MealSearchConstraints(budget=None, craving=query, search_mode="experimental"),
    )
    assert result.applied_search_mode == "ordinary"
    assert result.experimental_status == "not_applicable"


@pytest.mark.parametrize(
    "failure,reason",
    [(ValueError, "unavailable"), (TimeoutError, "timeout"), (source_aware.BusyError, "busy")],
)
def test_experimental_failure_retains_exact_ordinary_results(
    monkeypatch, baseline, failure, reason
):
    class Engine:
        def rank(self, *args):
            raise failure("private source diagnostic")

    monkeypatch.setattr(source_aware, "get_engine", lambda: Engine())
    rows = [meal([requirement()], id=i) for i in [1, 2]]
    ordinary = recommend_from_candidates(
        rows, MealSearchConstraints(budget=None, craving="crispy rice")
    )
    result = recommend_from_candidates(
        rows, MealSearchConstraints(budget=None, craving="crispy rice", search_mode="experimental")
    )
    assert result.recommendations == ordinary.recommendations
    assert result.catalog_revision == ordinary.catalog_revision
    assert result.applied_search_mode == "ordinary" and result.experimental_status == "fallback"
    assert result.experimental_fallback_reason == reason
    assert "private" not in result.model_dump_json()


def test_operator_disable_is_honest_and_ordinary_stays_working(monkeypatch, baseline):
    monkeypatch.setattr(
        source_aware, "get_settings", lambda: SimpleNamespace(experimental_search_enabled=False)
    )
    monkeypatch.setattr(source_aware, "get_engine", lambda: pytest.fail("disabled load"))
    result = recommend_from_candidates(
        [meal([requirement()])],
        MealSearchConstraints(budget=None, craving="crispy rice", search_mode="experimental"),
    )
    assert result.experimental_fallback_reason == "disabled"


def test_public_contract_defaults_and_experimental_metadata(catalog_client, monkeypatch, baseline):
    monkeypatch.setattr(
        source_aware,
        "get_engine",
        lambda: SimpleNamespace(
            rank=lambda q, order, docs, scores: (list(reversed(order)), dict.fromkeys(order, 1.0))
        ),
    )
    ordinary = catalog_client.post("/api/v1/recommendations", json={"budget": None}).json()
    assert ordinary["requested_search_mode"] == ordinary["applied_search_mode"] == "ordinary"
    result = catalog_client.post(
        "/api/v1/recommendations",
        json={"budget": None, "craving": "crispy rice", "search_mode": "experimental"},
    )
    assert result.status_code == 200
    assert result.json()["applied_search_mode"] == "experimental"
    assert result.json()["total_feasible"] == ordinary["total_feasible"]
    invalid = catalog_client.post(
        "/api/v1/recommendations", json={"budget": None, "search_mode": "secret-path"}
    )
    assert invalid.status_code == 422
    assert "secret-path" not in invalid.text
    schema = catalog_client.get("/openapi.json").json()["components"]["schemas"]
    assert schema["MealSearchConstraints"]["properties"]["search_mode"]["default"] == "ordinary"
    assert (
        "experimental"
        in schema["RecommendationResponse"]["properties"]["applied_search_mode"]["enum"]
    )


@pytest.mark.parametrize(
    "output",
    [
        ([1, 1], {1: 1.0}),
        ([1, 99], {1: 1.0, 99: 2.0}),
        ([2, 1], {1: float("nan"), 2: 1.0}),
        ([2, 1], {1: 1.0}),
    ],
)
def test_malformed_rankings_cannot_replace_ordinary(monkeypatch, baseline, output):
    monkeypatch.setattr(source_aware, "get_engine", lambda: SimpleNamespace(rank=lambda *a: output))
    result = recommend_from_candidates(
        [meal([requirement()], id=i) for i in [1, 2]],
        MealSearchConstraints(budget=None, craving="crispy rice", search_mode="experimental"),
    )
    assert result.applied_search_mode == "ordinary" and result.experimental_status == "fallback"
