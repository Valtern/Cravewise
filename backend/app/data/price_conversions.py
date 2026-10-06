"""Reviewed target-unit estimates derived from validated native-price totals."""

import json
from decimal import Decimal
from pathlib import Path

from app.data.ingestion.parsers import digest

REGISTRY = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))


def converted_references(references: list[dict]) -> list[dict]:
    """No densities, guessed yields or conversion chaining; retain parent evidence."""
    result = []
    for reference in references:
        parent = reference["data"]
        if parent.get("conversion"):
            continue
        for rule in REGISTRY["rules"]:
            if (parent["source"], parent["canonical"], parent["unit"]) != (
                rule["source"],
                rule["canonical"],
                rule["source_unit"],
            ):
                continue
            # Use the parent's unrounded native total, not its rounded 100g price.
            numerator = Decimal(parent["native_price_sum"]) * Decimal(rule["grams_per_target_unit"])
            denominator = Decimal(parent["sample_count"]) * Decimal(parent["native_quantity"])
            cents, remainder = divmod(numerator * 100, denominator)
            amount = (cents + bool(remainder)) / 100
            conversion = rule | {
                "registry_version": REGISTRY["version"],
                "reviewed_at": REGISTRY["reviewed_at"],
                "parent_reference_fingerprint": reference["fingerprint"],
                "arithmetic": (
                    "native_price_sum * grams_per_target_unit / (sample_count * native_quantity)"
                ),
                "numerator": str(numerator),
                "denominator": str(denominator),
                "rounding": "upward once at the final target reference boundary",
            }
            data = parent | {
                "policy": REGISTRY["version"],
                "unit": rule["target_unit"],
                "reference_quantity": rule["target_reference_quantity"],
                "rounded_price": format(amount, ".2f"),
                "conversion": conversion,
            }
            fingerprint = digest({k: v for k, v in data.items() if k != "raw_row_hashes"})
            result.append({"fingerprint": fingerprint, "data": data})
    return result
