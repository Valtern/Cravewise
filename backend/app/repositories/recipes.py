"""Recipe catalog queries. Future candidate retrieval can grow here."""

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload, with_loader_criteria

from app.core.recipe_quality import POLICY
from app.models import (
    DailyPriceReference,
    ImportedRecipe,
    Ingredient,
    IngredientPrice,
    Recipe,
    RecipeIngredient,
)


def list_recipes(session: Session, *, limit: int) -> list[Recipe]:
    statement = (
        select(Recipe)
        .where(Recipe.is_active.is_(True))
        .options(joinedload(Recipe.import_record))
        .order_by(Recipe.name, Recipe.id)
        .limit(limit)
    )
    return list(session.scalars(statement))


def list_recipe_candidates(session: Session, *, scope: str = "all") -> list[Recipe]:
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
    if scope != "all":
        review = ImportedRecipe.data["quality_review"]
        categories = ["main", "breakfast"] if scope == "meals" else [scope]
        valid = and_(
            review["policy"].as_string() == POLICY,
            review["content_hash"].as_string() == ImportedRecipe.content_hash,
            review["category"].as_string().in_(categories),
        )
        if scope in {"meals", "main"}:
            valid = or_(ImportedRecipe.id.is_(None), valid)
        statement = statement.outerjoin(Recipe.import_record).where(valid)
    return list(session.scalars(statement))
