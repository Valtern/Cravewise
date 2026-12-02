"""Additive browse contract for recipes without a complete purchase estimate."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.constraints import MealSearchConstraints
from app.schemas.recommendations import Recommendation


class IncompleteCostConstraints(MealSearchConstraints):
    budget: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


class IncompleteCostRecipe(Recommendation):
    estimated_additional_cost: None = None
    craving: None = None
    known_subtotal: Decimal | None


class IncompleteCostResponse(BaseModel):
    currency: Literal["TWD"] = "TWD"
    total_unresolved: int = 0
    catalog_revision: str | None = None
    confirmed_price_revision: str | None = None
    guidance: Literal["restriction_guidance", "food_safety_guidance"] | None = None
    recipes: list[IncompleteCostRecipe] = Field(default_factory=list)
