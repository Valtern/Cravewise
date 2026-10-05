"""Recipe catalog queries. Future candidate retrieval can grow here."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Ingredient, IngredientPrice, Recipe, RecipeIngredient


def list_recipes(session: Session, *, limit: int) -> list[Recipe]:
    statement = select(Recipe).order_by(Recipe.name, Recipe.id).limit(limit)
    return list(session.scalars(statement))


def list_recipe_candidates(session: Session) -> list[Recipe]:
    """Load the small catalog and its evaluation inputs without per-recipe queries."""
    statement = (
        select(Recipe)
        .options(
            selectinload(Recipe.tags),
            selectinload(Recipe.ingredients)
            .joinedload(RecipeIngredient.ingredient)
            .selectinload(Ingredient.prices)
            .joinedload(IngredientPrice.observation),
        )
        .order_by(Recipe.name, Recipe.id)
    )
    return list(session.scalars(statement))
