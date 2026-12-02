"""Public recipe response fields."""

from pydantic import BaseModel, ConfigDict

from app.core.recipe_curation import safety_review
from app.core.recipe_quality import recipe_quality
from app.core.recipe_rights import ATTRIBUTED_SOURCES, recipe_credit


class RecipeAttribution(BaseModel):
    source: str
    page_title: str
    source_url: str
    revision_url: str
    revision_id: str
    history_url: str
    license_name: str
    license_url: str
    credit: str
    changes: str
    additional_credit: str = ""
    additional_source_url: str | None = None


class RecipeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    prep_minutes: int | None
    servings: int | None
    cuisine: str | None
    attribution: RecipeAttribution | None = None
    recipe_kind: str | None = None


def recipe_summary(recipe) -> RecipeSummary:
    summary = RecipeSummary.model_validate(recipe)
    row = recipe.import_record
    quality = recipe_quality(recipe)
    if quality:
        summary = summary.model_copy(update={"recipe_kind": quality["category"]})
    if row and row.source in ATTRIBUTED_SOURCES:
        data = row.operational_data
        license_ = data.get("license") or {}
        credit = recipe_credit(data)
        if note := safety_review(recipe).get("attribution_note"):
            credit["changes"] += " " + note
        attribution = RecipeAttribution(
            source=row.source,
            page_title=data.get("page_title") or recipe.name,
            source_url=row.source_url,
            revision_url=data.get("revision_url") or row.source_url,
            revision_id=data.get("revision_id") or "",
            history_url=license_.get("history_url", row.source_url + "?action=history"),
            **credit,
        )
        summary = summary.model_copy(update={"attribution": attribution})
    return summary
