"""Structured feasible meals, with costs already evaluated by the backend."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.core.ingredients import Unit
from app.core.pricing import LINE_ROUNDING_POLICY
from app.schemas.recipes import RecipeSummary


class IngredientRequirement(BaseModel):
    name: str
    quantity: Decimal | None
    unit: str
    source_measure: str | None = None
    related_forms: list[str] = Field(default_factory=list)


class PricingProvenance(BaseModel):
    basis: Literal["official_daily", "official_observation", "legacy_fallback", "modeled_reference"]
    price_id: int | None
    source: str | None
    kind: Literal["retail", "wholesale"] | None
    observed_at: datetime | None
    modeled_on: date | None = None
    model: dict | None = None
    fingerprint: str | None
    reference_quantity: Decimal
    reference_unit: Unit
    reference_price: Decimal
    unrounded_line_cost: Decimal
    line_rounding_policy: Literal["whole-twd-line-ceiling-v1"] = LINE_ROUNDING_POLICY
    evidence_class: Literal[
        "direct_official",
        "standard_unit",
        "edible_yield",
        "modeled",
        "category_estimate",
        "synthetic",
    ]
    conversion: dict | None = None
    quantity_independent_zero: bool = False


class MissingIngredient(IngredientRequirement):
    quantity_estimate: dict | None = None
    estimated_cost: Decimal | None
    pricing: PricingProvenance | None
    cost_unavailable_reason: Literal["unknown_quantity", "unsupported_unit", "unpriced"] | None = (
        None
    )


class CravingEvidence(BaseModel):
    model: str = "all-MiniLM-L6-v2-int8"
    policy: str = "cosine-phase1-ties-v1"
    score: float
    cosine: float
    lexical: float
    representation_sha256: str


class Recommendation(RecipeSummary):
    instructions: str
    tags: list[str]
    covered_ingredients: list[IngredientRequirement]
    missing_ingredients: list[MissingIngredient]
    # Null means an incomplete total, never zero or the sum of priced lines.
    estimated_additional_cost: Decimal | None
    cost_is_approximate: bool = False
    craving: CravingEvidence | None = None


class RecipeDiscovery(BaseModel):
    catalog_total: int
    categories: dict[str, int]
    category_total: int
    # One deterministic first exclusion reason per recipe, not additive tags.
    excluded: dict[str, int]


class RecommendationResponse(BaseModel):
    requested_search_mode: Literal["ordinary", "experimental"] = "ordinary"
    applied_search_mode: Literal["ordinary", "experimental"] = "ordinary"
    experimental_status: Literal["not_requested", "applied", "not_applicable", "fallback"] = (
        "not_requested"
    )
    experimental_fallback_reason: (
        Literal["disabled", "loading", "unavailable", "busy", "timeout"] | None
    ) = None
    craving_status: Literal[
        "empty",
        "vague",
        "restriction_guidance",
        "food_safety_guidance",
        "no_candidates",
        "weak_match",
        "source_title",
        "semantic",
        "unavailable",
    ] = "empty"
    craving_answerability: Literal["no_confirmed_match"] | None = None
    currency: Literal["TWD"] = "TWD"
    catalog_revision: str | None = None
    total_feasible: int
    recommendations: list[Recommendation]
    discovery: RecipeDiscovery | None = None
    confirmed_price_revision: str | None = None
