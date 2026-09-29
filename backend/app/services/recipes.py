"""Application-facing recipe catalog operation."""

from sqlalchemy.orm import Session

from app.repositories.recipes import list_recipes
from app.schemas.recipes import RecipeSummary


def list_recipe_summaries(session: Session, *, limit: int) -> list[RecipeSummary]:
    return [RecipeSummary.model_validate(recipe) for recipe in list_recipes(session, limit=limit)]
