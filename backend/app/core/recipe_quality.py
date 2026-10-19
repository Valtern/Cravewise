"""Reviewed catalog visibility, separate from hard dietary and cost constraints."""

KINDS = {"main", "breakfast", "side", "snack", "dessert", "beverage", "component", "incomplete"}
POLICY = "recipe-quality-v1"


def recipe_quality(recipe) -> dict | None:
    row = recipe.import_record
    if row is None:
        return None
    if not isinstance(row.operational_data, dict):
        return None
    data = row.operational_data.get("quality_review")
    if (
        isinstance(data, dict)
        and data.get("policy") == POLICY
        and data.get("content_hash") == row.content_hash
        and data.get("category") in KINDS
    ):
        return data
    return None


def in_recipe_scope(recipe, scope: str) -> bool:
    quality = recipe_quality(recipe)
    # Legacy unimported development fixtures retain their existing behavior.
    # Imported records need a source-bound review for the default Meals scope.
    kind = quality["category"] if quality else "main" if not recipe.import_record else "unreviewed"
    if kind == "incomplete":
        return False
    if scope == "all":
        return True
    return kind in {"main", "breakfast"} if scope == "meals" else kind == scope
