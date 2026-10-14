"""Fail-closed reading of frozen, offline household-quantity estimates.

Operational metadata lives alongside curation in ImportedRecipe.data; the pinned
source payload, content_hash and authored RecipeIngredient fields are unchanged.
No external data or quantity generation runs on the recommendation path.
"""

import hashlib
import json
import re
from decimal import ROUND_CEILING, Decimal, InvalidOperation, localcontext

POLICY = "household-portions-v1"


def checksum(payload: dict) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def binding(item) -> dict:
    return {
        "source_hash": item.recipe.import_record.content_hash,
        "ingredient": item.ingredient.normalized_name,
        # Numeric storage may pad 1 to 1.000; value-equivalent bindings replay.
        "quantity": str(item.quantity.normalize()) if item.quantity is not None else None,
        "unit": item.unit,
        "source_measure": item.source_measure,
        "servings": item.recipe.servings,
        "recipe_hash": checksum(
            {"name": item.recipe.name, "instructions": item.recipe.instructions}
        ),
    }


def usable_quantity_estimate(item, *, candidate: dict | None = None) -> dict | None:
    row = item.recipe.import_record
    if row is None:
        return None
    if candidate is None:
        estimates = row.operational_data.get("quantity_estimates", {})
        if not isinstance(estimates, dict):
            return None
        payload = estimates.get(item.ingredient.normalized_name)
    else:
        payload = candidate
    try:
        if not isinstance(payload, dict) or payload.get("policy") != POLICY:
            return None
        if not re.fullmatch(r"[0-9a-f]{64}", payload.get("input_hash", "")):
            return None
        body = {k: v for k, v in payload.items() if k != "checksum"}
        if checksum(body) != payload["checksum"] or payload["binding"] != binding(item):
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
