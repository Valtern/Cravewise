from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.database import Base
from app.core.quantity_estimates import usable_quantity_estimate
from app.data.promote_evidence_repairs import promote_evidence_repairs
from app.repositories.recipes import list_recipe_candidates
from app.schemas.constraints import MealSearchConstraints
from app.services.recommendations import safety_blockers
from research.phase1.snapshot import candidates, load

SNAPSHOT = Path(__file__).resolve().parents[1] / "research/asian_catalog/catalog_expanded.json.gz"


@pytest.fixture
def database():
    frozen, _ = load(SNAPSHOT)
    frozen["recipes"] = [
        row
        for row in frozen["recipes"]
        if row["import"]["external_id"] in {"39237", "483749", "10-2921-page-40", "danish-pancake"}
    ]
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        session.add_all(candidates(frozen))
    try:
        yield engine
    finally:
        engine.dispose()


def test_promotion_is_dry_run_by_default_repeatable_and_caller_owned(database):
    with Session(database) as session:
        recipes = {r.name: r for r in list_recipe_candidates(session)}
        stir_fry = recipes["Chicken and Celery Stir-Fry"]
        scallions = next(
            i for i in stir_fry.ingredients if i.ingredient.normalized_name == "green onion"
        )
        oatmeal = recipes["Baked Oatmeal"]
        chips = recipes["Chipsi mayai"]
        vegetarian = MealSearchConstraints(budget=None, restrictions=["vegetarian"])
        vegan = MealSearchConstraints(budget=None, restrictions=["vegan"])
        assert scallions.quantity is None and usable_quantity_estimate(scallions) is None
        assert "diet_not_declared" in safety_blockers(oatmeal, vegetarian)

        preview = promote_evidence_repairs(session)
        assert preview["quantities_planned"] > 0
        assert preview["restrictions_planned"] > 0
        assert preview["quantities_applied"] == preview["restrictions_applied"] == 0
        assert not session.dirty

        result = promote_evidence_repairs(session, dry_run=False)
        assert result["quantities_applied"] == preview["quantities_planned"]
        assert result["restrictions_applied"] == preview["restrictions_planned"]
        assert result["prices_changed"] == 0
        assert (
            scallions.quantity is None
            and usable_quantity_estimate(scallions)["quantity"] == "6.900"
        )
        assert not safety_blockers(oatmeal, vegetarian)
        assert "restriction" in safety_blockers(oatmeal, vegan)
        assert "restriction" in safety_blockers(chips, vegan)
        assert "peanut" in chips.import_record.data["curation"]["uncertain_restrictions"]
        assert promote_evidence_repairs(session)["recipes_updated"] == 0
        session.rollback()

    with Session(database) as session:
        result = promote_evidence_repairs(session)
        assert result == preview


def test_promotion_holds_changed_recipe_and_preserves_authoritative_amount(database):
    with Session(database) as session:
        recipes = {r.name: r for r in list_recipe_candidates(session)}
        recipes["Baked Oatmeal"].instructions += "\nAdd bacon before serving."
        stir_fry = recipes["Chicken and Celery Stir-Fry"]
        scallions = next(
            i for i in stir_fry.ingredients if i.ingredient.normalized_name == "green onion"
        )
        scallions.source_measure = "3 Tbsp scallions, minced"
        result = promote_evidence_repairs(session, dry_run=False)
        assert result["restrictions_applied"] == 0
        assert usable_quantity_estimate(scallions) is None
        assert all(tag.name != "vegetarian" for tag in recipes["Baked Oatmeal"].tags)

        scallions.source_measure = "1 Tbsp scallions, minced"
        scallions.quantity = 7
        promote_evidence_repairs(session, dry_run=False)
        assert scallions.quantity == 7 and usable_quantity_estimate(scallions) is None


def test_serving_reads_exact_amounts_and_economic_estimates_separately(database):
    with Session(database) as session, session.begin():
        promote_evidence_repairs(session, dry_run=False)

    with Session(database) as session:
        served = {r.name: r for r in list_recipe_candidates(session, serving=True)}
        milk = next(
            i
            for i in served["Danish Pancake"].ingredients
            if i.ingredient.normalized_name == "milk"
        )
        assert milk.source_measure == "9 dl milk"
        assert milk.quantity == 900 and milk.unit == "ml"
        assert usable_quantity_estimate(milk) is None
        scallions = next(
            i
            for i in served["Chicken and Celery Stir-Fry"].ingredients
            if i.ingredient.normalized_name == "green onion"
        )
        assert scallions.quantity is None
        estimate = usable_quantity_estimate(scallions)
        assert estimate["quantity"] == "6.900"
        assert estimate["parts"][0]["portion_id"] == "85879"
        assert not safety_blockers(
            served["Baked Oatmeal"], MealSearchConstraints(budget=None, restrictions=["vegetarian"])
        )
