"""Recipe catalog queries. Future candidate retrieval can grow here."""

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload, with_loader_criteria

from app.models import DailyPriceReference, Ingredient, IngredientPrice, Recipe, RecipeIngredient


def list_recipes(session: Session, *, limit: int) -> list[Recipe]:
    statement = (
        select(Recipe)
        .where(Recipe.is_active.is_(True))
        .options(joinedload(Recipe.import_record))
        .order_by(Recipe.name, Recipe.id)
        .limit(limit)
    )
    return list(session.scalars(statement))


def list_recipe_candidates(session: Session) -> list[Recipe]:
    """Load the small catalog and its evaluation inputs without per-recipe queries."""
    statement = (
        select(Recipe)
        .where(Recipe.is_active.is_(True))
        .options(
            joinedload(Recipe.import_record),
            selectinload(Recipe.tags),
            selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.prices)
            .joinedload(IngredientPrice.observation),
            selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.prices)
            .joinedload(IngredientPrice.daily_reference),
            # Archive derivations without loading the growing history for customers.
            with_loader_criteria(
                IngredientPrice,
                ~IngredientPrice.daily_reference.has()
                | IngredientPrice.daily_reference.has(DailyPriceReference.is_current.is_(True)),
            ),
        )
        .order_by(Recipe.name, Recipe.id)
    )
    return list(session.scalars(statement))
