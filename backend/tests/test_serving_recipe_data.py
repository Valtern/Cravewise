"""Customer reads omit archival text without altering persisted source evidence."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm import Session
from test_quantity_estimates import freeze, modeled_item

from app.core.database import Base
from app.data.seed_catalog import load_catalog, seed_catalog
from app.models import ImportedRecipe, Recipe
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import recommend_from_candidates


@pytest.mark.parametrize("minimal", [False, True])
def test_serving_projection_preserves_response_without_loading_or_mutating_source(minimal):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    evidence = {
        "quality_review": {
            "policy": "recipe-quality-v1",
            "content_hash": "a" * 64,
            "category": "main",
        },
        "curation": {"uncertain_restrictions": ["soy"]},
        "quantity_estimates": {},
        "license": {
            "name": "Source policy",
            "url": "https://example.test/license",
            "attribution": "Named institution",
        },
        "page_title": "Original source title",
        "revision_url": "https://example.test/revision",
        "revision_id": "published-edition",
        "semantic_metadata": {"native_title": "source title", "cuisines": ["Japanese"]},
        "original_source": {"text": "preserved archive " * 10000},
    }
    if minimal:
        for key in ("page_title", "revision_url", "revision_id", "semantic_metadata"):
            evidence.pop(key)
    with Session(engine) as session, session.begin():
        seed_catalog(session, load_catalog())
        recipe = session.scalars(select(Recipe).order_by(Recipe.id)).first()
        recipe.import_record = ImportedRecipe(
            source="maff",
            external_id="projection-fixture",
            source_url="https://example.test/r",
            fetched_at=datetime.now(UTC),
            content_hash="a" * 64,
            data=evidence,
        )
        recipe_id = recipe.id
    constraints = MealSearchConstraints(budget=None, recipe_scope="all", limit=100)
    with Session(engine) as session:
        original = recommend_from_candidates(list_recipe_candidates(session), constraints)
    statements = []
    event.listen(engine, "before_cursor_execute", lambda c, q, sql, *args: statements.append(sql))
    with Session(engine) as session:
        recipes = list_recipe_candidates(session, serving=True)
        imported = next(r.import_record for r in recipes if r.id == recipe_id)
        queries_after_load = len(statements)
        assert "original_source" not in imported.operational_data
        assert all(
            imported.operational_data[k] == v for k, v in evidence.items() if k != "original_source"
        )
        projected = recommend_from_candidates(recipes, constraints)
        assert projected.model_dump() == original.model_dump()
        assert len(statements) == queries_after_load
        with pytest.raises(InvalidRequestError):
            _ = imported.data
        assert not session.new and not session.dirty
        # The source-bound uncertainty gate must still apply to projected input.
        blocked = recommend_from_candidates(
            recipes, constraints.model_copy(update={"restrictions": ["soy"]})
        )
        assert recipe_id not in [r.id for r in blocked.recommendations]
    with Session(engine) as session, session.begin():
        row = session.scalars(select(ImportedRecipe)).one()
        assert row.data == evidence
        row.data = {**evidence, "curation": {"uncertain_restrictions": ["egg"]}}
    with Session(engine) as session:
        imported = next(
            r.import_record
            for r in list_recipe_candidates(session, serving=True)
            if r.id == recipe_id
        )
        assert imported.operational_data["curation"]["uncertain_restrictions"] == ["egg"]
    engine.dispose()


def test_projected_frozen_quantity_evidence_and_same_session_edits_enforce_budget():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    item = modeled_item()
    payload = freeze(item)
    with Session(engine) as session, session.begin():
        session.add(item.recipe)
    constraints = MealSearchConstraints(budget=100, recipe_scope="all")
    with Session(engine) as session:
        expected = recommend_from_candidates(list_recipe_candidates(session), constraints)
    with Session(engine) as session:
        recipes = list_recipe_candidates(session, serving=True)
        actual = recommend_from_candidates(recipes, constraints)
        assert actual.model_dump() == expected.model_dump()
        assert actual.total_feasible == 1
        assert actual.recommendations[0].missing_ingredients[0].quantity_estimate == payload
        # Explicit offline loading/editing after a serving read must take precedence
        # over the earlier projection, including during an uncommitted transaction.
        row = recipes[0].import_record
        session.refresh(row, ["data"])
        row.data = {**row.data, "quantity_estimates": {}}
        assert recommend_from_candidates(recipes, constraints).total_feasible == 0
        unlimited = recommend_from_candidates(
            recipes, constraints.model_copy(update={"budget": None})
        )
        assert (
            unlimited.recommendations[0].missing_ingredients[0].cost_unavailable_reason
            == "unknown_quantity"
        )
    engine.dispose()
