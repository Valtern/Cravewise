"""Minimal canonical pantry vocabulary."""

from pydantic import BaseModel, Field


class SubstitutionAdvice(BaseModel):
    alternative: str
    context: str
    guidance: str
    limitations: str
    source_url: str


class IngredientSummary(BaseModel):
    id: int
    name: str
    related_forms: list[str] = Field(default_factory=list)
    display_name: str = ""
    category: str = "Other ingredients"
    aliases: list[str] = Field(
        default_factory=list,
        description="Search terms only; submit name for pantry identity. Terms may be ambiguous.",
    )
    recipe_count: int = Field(default=0, ge=0)
    common_rank: int | None = Field(default=None, ge=0)
    substitution_advice: list[SubstitutionAdvice] = Field(default_factory=list)
