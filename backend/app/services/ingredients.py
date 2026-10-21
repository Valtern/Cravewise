"""Expose normalized names as the pantry selection contract."""

from sqlalchemy.orm import Session

from app.core.ingredient_presentation import ingredient_presentation
from app.core.ingredient_relationships import related_forms
from app.repositories.ingredients import list_ingredients
from app.schemas.ingredients import IngredientSummary


def list_ingredient_summaries(session: Session) -> list[IngredientSummary]:
    return [
        IngredientSummary(
            id=item.id,
            name=item.normalized_name,
            related_forms=related_forms(item.normalized_name),
            **ingredient_presentation(item.normalized_name),
        )
        for item in list_ingredients(session)
    ]
