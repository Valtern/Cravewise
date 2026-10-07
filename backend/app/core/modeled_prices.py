"""Read-only validation of frozen database model references; no model generation."""

import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation

MODEL_SOURCE = "price-model-v2"
MODEL_POLICY = "price-model-v2.1"
EVIDENCE_PRIORITY = {
    "direct_official": 5,
    "standard_unit": 4,
    "edible_yield": 3,
    "modeled": 2,
    "category_estimate": 1,
    "synthetic": 0,
}


def model_payload(price) -> dict | None:
    reference = price.daily_reference
    if reference and reference.source == MODEL_SOURCE:
        return reference.data if isinstance(reference.data, dict) else {}
    return None


def usable_model(price, today: date) -> bool:
    """Corrupt, future, stale or unsupported models cannot displace fallback."""
    data = model_payload(price)
    if data is None:
        return False
    try:
        encoded = json.dumps(
            data, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
        return (
            data["policy"] == MODEL_POLICY
            and data["evidence_class"] in {"modeled", "category_estimate"}
            and data["method"]
            in {
                "family_upper_median",
                "historical_food_cpi",
                "cross_market_ratio",
                "yield_acquisition_equivalent",
            }
            and data["confidence"] == "low"
            and data["valid_days"] == 90
            and 0 <= (today - date.fromisoformat(data["modeled_on"])).days <= 90
            and len(data["input_hash"]) == 64
            and price.unit == data["unit"]
            and price.ingredient.normalized_name == data["canonical"]
            and price.quantity == Decimal(data["reference_quantity"])
            and price.estimated_price == Decimal(data["rounded_price"])
            and Decimal(data["exact_reference_price"]).is_finite()
            and Decimal(data["exact_reference_price"]) > 0
            and hashlib.sha256(encoded).hexdigest() == price.daily_reference.fingerprint
        )
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return False
