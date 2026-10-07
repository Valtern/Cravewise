"""Structured feasible meals, with costs already evaluated by the backend."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.core.ingredients import Unit
from app.core.pricing import LINE_ROUNDING_POLICY
from app.schemas.recipes import RecipeSummary


class IngredientRequirement(BaseModel):
    name: str
    quantity: Decimal | None
    unit: Unit
    source_measure: str | None = None


class PricingProvenance(BaseModel):
    basis: Literal["official_daily", "official_observation", "legacy_fallback"]
    price_id: int | None
    source: str | None
    kind: Literal["retail", "wholesale"] | None
    observed_at: datetime
    fingerprint: str | None
    reference_quantity: Decimal
    reference_unit: Unit
    reference_price: Decimal
    unrounded_line_cost: Decimal
    line_rounding_policy: Literal["whole-twd-line-ceiling-v1"] = LINE_ROUNDING_POLICY
    evidence_class: Literal["direct_official", "standard_unit", "edible_yield", "synthetic"]
    conversion: dict | None = None


class MissingIngredient(IngredientRequirement):
    quantity: Decimal
    estimated_cost: Decimal
    pricing: PricingProvenance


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
