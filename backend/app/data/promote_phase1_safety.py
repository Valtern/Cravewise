"""Apply the source-bound corrections after appending the Phase 1 recipe bundles."""

import json
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session, joinedload

from app.models import ImportedRecipe, Ingredient, Recipe, RecipeIngredient

DATA = Path(__file__).with_name("phase1_catalog_safety.json")
POLICY = "phase1-catalog-safety-v1"


def promote_phase1_safety(session: Session, *, dry_run: bool = True) -> dict:
    bundle = json.loads(DATA.read_bytes())
    reviews = {(r["source"], r["external_id"]): r for r in bundle["recipes"]}
    if bundle["policy"] != POLICY or not reviews or len(reviews) != len(bundle["recipes"]):
        raise ValueError("Invalid Phase 1 safety bundle")
    imports = session.scalars(
        select(ImportedRecipe)
        .where(tuple_(ImportedRecipe.source, ImportedRecipe.external_id).in_(list(reviews)))
        .options(
            joinedload(ImportedRecipe.recipe)
            .selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
        )
    ).all()
    if len(imports) != len(reviews):
        raise ValueError("Phase 1 safety bundle requires both admitted recipe batches")

    plan = []
    for imported in imports:
        review = reviews[imported.source, imported.external_id]
        if (
            not imported.recipe
            or not imported.recipe.is_active
            or review["content_hash"] != imported.content_hash
        ):
            raise ValueError(f"Phase 1 safety source changed: {imported.external_id}")
        recipe = imported.recipe
        lines = {line.ingredient.normalized_name: line for line in recipe.ingredients}
        correction = {k: v for k, v in review.items() if k not in {"source", "external_id"}}
        prior = imported.data.get("phase1_safety")
        if prior is not None and prior != correction:
            raise ValueError(f"Phase 1 safety review changed: {imported.external_id}")

        water = review.get("required_water")
        amount = None
        if water:
            amount = Decimal(water["quantity"]) if water["quantity"] is not None else None
            existing = lines.get("water")
            actual = (
                (existing.quantity, existing.unit, existing.source_measure, existing.is_optional)
                if existing
                else None
            )
            expected = (amount, "ml", water["source_measure"], False) if prior else None
            if actual != expected:
                raise ValueError(f"Phase 1 safety water evidence changed: {imported.external_id}")
        targets = lines.keys() | ({"water"} if water else set())
        replacement = review.get("method_replacement")
        holds = review.get("uncertain_restrictions", [])
        if (
            set(holds) != ({"peanut", "soy"} if "cooking oil" in lines else set())
            or review.get("display_measures", {}).keys() - targets
            or (replacement and recipe.instructions.count(replacement[0]) != 1)
        ):
            raise ValueError(f"Phase 1 safety preparation changed: {imported.external_id}")
        if prior is None:
            plan.append((imported, correction, water, amount))

    water_ingredient = session.scalar(
        select(Ingredient).where(Ingredient.normalized_name == "water")
    )
    if water_ingredient is None and any(water for _, _, water, _ in plan):
        raise ValueError("Phase 1 safety bundle requires the existing water identity")
    if not dry_run:
        for imported, correction, water, amount in plan:
            imported.data = {**imported.data, "phase1_safety": correction}
            if water:
                imported.recipe.ingredients.append(
                    RecipeIngredient(
                        ingredient=water_ingredient,
                        quantity=amount,
                        unit="ml",
                        source_measure=water["source_measure"],
                        is_optional=False,
                    )
                )
        session.flush()
    return {"recipes_updated": len(plan), "required_water_rows": sum(bool(r[2]) for r in plan)}
