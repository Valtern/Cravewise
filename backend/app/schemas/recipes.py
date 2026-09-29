"""Public recipe response fields."""

from pydantic import BaseModel, ConfigDict


class RecipeSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    prep_minutes: int
    servings: int
    cuisine: str | None
