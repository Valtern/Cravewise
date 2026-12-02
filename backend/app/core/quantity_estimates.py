"""Fail-closed reading of frozen, offline household-quantity estimates.

Operational metadata lives alongside curation in ImportedRecipe.data; the pinned
source payload, content_hash and authored RecipeIngredient fields are unchanged.
No external data or quantity generation runs on the recommendation path.
"""

import hashlib
import json
import re
from decimal import ROUND_CEILING, Decimal, InvalidOperation, localcontext
from functools import cache

POLICY = "household-portions-v1"


def checksum(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def binding(item) -> dict:
    return _binding(item, item.ingredient.normalized_name, _recipe_binding(item.recipe))


def _recipe_binding(recipe):
    return (
        recipe.import_record.content_hash,
        recipe.servings,
        checksum({"name": recipe.name, "instructions": recipe.instructions}),
    )


def _binding(item, name, recipe_binding) -> dict:
    source_hash, servings, recipe_hash = recipe_binding
    return {
        "source_hash": source_hash,
        "ingredient": name,
        # Numeric storage may pad 1 to 1.000; value-equivalent bindings replay.
        "quantity": str(item.quantity.normalize()) if item.quantity is not None else None,
        "unit": item.unit,
        "source_measure": item.source_measure,
        "servings": servings,
        "recipe_hash": recipe_hash,
    }


def usable_quantity_estimate(item, *, candidate: dict | None = None) -> dict | None:
    recipe = item.recipe
    if candidate is None:
        return quantity_estimate_lookup(recipe)(item)
    if recipe.import_record is None:
        return None
    return _validated(
        item, item.ingredient.normalized_name, candidate, lambda: _recipe_binding(recipe)
    )


def quantity_estimate_lookup(recipe):
    """Bind to one recipe for the duration of an evaluation."""
    row = recipe.import_record
    estimates = row.operational_data.get("quantity_estimates") if row else None
    if not isinstance(estimates, dict) or not estimates:
        return _no_estimate

    @cache
    def recipe_binding():
        return _recipe_binding(recipe)

    def lookup(item):
        name = item.ingredient.normalized_name
        return _validated(item, name, estimates.get(name), recipe_binding)

    return lookup


def _no_estimate(item):
    return None


def _validated(item, name, payload, recipe_binding) -> dict | None:
    try:
        if not isinstance(payload, dict) or payload.get("policy") != POLICY:
            return None
        if not re.fullmatch(r"[0-9a-f]{64}", payload.get("input_hash", "")):
            return None
        body = {k: v for k, v in payload.items() if k != "checksum"}
        if checksum(body) != payload["checksum"] or payload["binding"] != _binding(
            item, name, recipe_binding()
        ):
            return None
        if payload["unit"] not in {"g", "ml", "piece"} or not payload["parts"]:
            return None
        with localcontext() as context:
            context.prec = 50
            total = Decimal(0)
            for part in payload["parts"]:
                factors = [Decimal(v) for v in part["factors"]]
                if not factors or any(not n.is_finite() or n <= 0 for n in factors):
                    return None
                value = Decimal(1)
                for factor in factors:
                    value *= factor
                total += value
            quantity = Decimal(payload["quantity"])
            if not quantity.is_finite() or not 0 < quantity < Decimal("1000000000"):
                return None
            if (
                payload["quantity_rounding"] != "ceiling-0.001-v1"
                or Decimal(payload["unrounded_quantity"]) != total
            ):
                return None
            if (
                total.quantize(Decimal(".001"), rounding=ROUND_CEILING) != quantity
                or not payload["assumptions"]
            ):
                return None
        return payload
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return None
