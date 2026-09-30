"""Structured feasible meals, with costs already evaluated by the backend."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.core.ingredients import Unit
from app.schemas.recipes import RecipeSummary


class IngredientRequirement(BaseModel):
    name: str
    quantity: Decimal
    unit: Unit


class MissingIngredient(IngredientRequirement):
    estimated_cost: Decimal


class Recommendation(RecipeSummary):
    instructions: str
    tags: list[str]
    covered_ingredients: list[IngredientRequirement]
    missing_ingredients: list[MissingIngredient]
    estimated_additional_cost: Decimal


class RecommendationResponse(BaseModel):
    currency: Literal["TWD"] = "TWD"
    total_feasible: int
    recommendations: list[Recommendation]
